import argparse
import glob
import hashlib
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from decimal import Decimal
from PIL import Image, ImageOps

VERSION = "0.1.1"
ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT / "upstream-integration"
LOGS = ROOT / "logs" / "cli"

IMAGE_EXTS = {
    ".png", ".jpg", ".jpeg", ".webp",
    ".bmp", ".tif", ".tiff"
}

FORMATS = {
    "png": "PNG",
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "webp": "WEBP",
    "bmp": "BMP",
    "tiff": "TIFF",
    "tif": "TIFF"
}


def device_options(p):
    p.add_argument("--device", choices=["auto", "gpu", "cpu"],
                   default="auto", help="Compute device (default: auto)")
    p.add_argument("--gpu-id", type=int, choices=[0], default=0,
                   help="GPU index; currently validated for GPU 0")
    p.add_argument("-v", "--verbose", action="store_true",
                   help="Show full codec output")


def file_options(p):
    p.add_argument("input", help="Input file, wildcard or directory")
    p.add_argument("destination", nargs="?", help="Output file")
    p.add_argument("-o", "--output", help="Output file or directory")
    p.add_argument("--recursive", action="store_true",
                   help="Process subdirectories")
    p.add_argument("-f", "--force", action="store_true",
                   help="Allow replacement of existing output")
    device_options(p)


def encode_options(p):
    g = p.add_mutually_exclusive_group()
    g.add_argument("-b", "--bpp", type=Decimal,
                   help="Target bits per pixel (default: 0.5)")
    g.add_argument("-r", "--ratio", type=Decimal,
                   help="Maximum output/input size ratio, e.g. 0.35")
    p.add_argument("-p", "--profile", choices=["simple", "high"],
                   default="simple", help="Codec profile")
    p.add_argument("--tools", choices=["on", "off"],
                   default="off", help="Additional codec tools")


parser = argparse.ArgumentParser(
    prog="jai",
    description="JPEG AI native Windows CLI",
    epilog="Aliases: -e / --encode, -d / --decode. "
           "Use jai encode --help or jai decode --help."
)
parser.add_argument("--version", action="version", version=VERSION)

sub = parser.add_subparsers(dest="command", required=True)

enc = sub.add_parser("encode", help="Encode image to JPEG AI")
file_options(enc)
encode_options(enc)

dec = sub.add_parser("decode", help="Decode JPEG AI image")
file_options(dec)
dec.add_argument("--format", choices=FORMATS,
                 help="Output format (default: PNG)")
dec.add_argument("-q", "--quality", type=int, default=98,
                 help="JPEG/WebP quality, 1-100 (default: 98)")

info = sub.add_parser("info", help="File size and SHA-256")
info.add_argument("input")

doctor = sub.add_parser("doctor", help="Check runtime and GPU")
device_options(doctor)

bench = sub.add_parser("benchmark", help="Measure one image roundtrip")
bench.add_argument("input")
device_options(bench)
encode_options(bench)


def runtime_env(args):
    env = os.environ.copy()
    env.pop("HIP_VISIBLE_DEVICES", None)
    env.pop("CUDA_VISIBLE_DEVICES", None)

    if args.device != "cpu":
        env["CUDA_VISIBLE_DEVICES"] = str(args.gpu_id)
        probe = subprocess.run(
            [sys.executable, "-c",
             "import torch; print(int(torch.cuda.is_available()))"],
            env=env, capture_output=True, text=True
        )
        if probe.returncode:
            raise RuntimeError(probe.stderr.strip())

        lines = probe.stdout.strip().splitlines()
        available = bool(lines and lines[-1] == "1")

        if available:
            return "gpu", env
        if args.device == "gpu":
            raise RuntimeError("Requested GPU is unavailable")

    env["HIP_VISIBLE_DEVICES"] = "-1"
    env["CUDA_VISIBLE_DEVICES"] = "-1"
    return "cpu", env


def run_codec(module, options, args, device, env):
    LOGS.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable, "-m", module,
        *map(str, options),
        "--device", device,
        "-Profilers.gpu_memory_usage", "0"
    ]

    with tempfile.NamedTemporaryFile(
        prefix="jai-", suffix=".log",
        dir=LOGS, mode="w", encoding="utf-8",
        delete=False
    ) as log:
        proc = subprocess.Popen(
            cmd, cwd=REPO, env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace"
        )

        for line in proc.stdout:
            log.write(line)
            if args.verbose:
                print(line, end="", flush=True)

        code = proc.wait()
        log_path = Path(log.name)

    if code != 0:
        tail = log_path.read_text(
            encoding="utf-8", errors="replace"
        ).splitlines()[-12:]
        print("\n".join(tail), file=sys.stderr)
        raise RuntimeError(
            f"Codec exit {code}. Log: {log_path}"
        )


def rgb_image(path):
    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def publish(source, destination, force):
    import shutil

    fd, name = tempfile.mkstemp(
        prefix=".jai-publish-",
        suffix=".tmp",
        dir=destination.parent
    )
    os.close(fd)
    staged = Path(name)

    try:
        shutil.copyfile(source, staged)

        if force:
            os.replace(staged, destination)
        else:
            os.rename(staged, destination)
    finally:
        staged.unlink(missing_ok=True)


def encode_image(source, destination, args, device, env):
    destination.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()

    with tempfile.TemporaryDirectory(
        prefix="jai-", dir=destination.parent
    ) as tmp:
        tmp = Path(tmp)
        raster = tmp / "input.png"
        result = tmp / "output.jai"

        image = rgb_image(source)
        width, height = image.size
        image.save(raster)

        budget = None

        if args.ratio is not None:
            budget = int(
                Decimal(source.stat().st_size) * args.ratio
            )
            candidates = [100, 85, 70, 55, 40, 30, 20, 15, 10]
        else:
            bpp = args.bpp if args.bpp is not None else Decimal("0.5")
            candidates = [int(bpp * 100)]

        for target in candidates:
            result.unlink(missing_ok=True)

            run_codec(
                "src.reco.coders.encoder",
                [
                    raster, result,
                    "--cfg",
                    f"cfg/tools_{args.tools}.json",
                    f"cfg/profiles/{args.profile}.json",
                    "--set_target_bpp", target
                ],
                args, device, env
            )

            if not result.is_file() or result.stat().st_size == 0:
                raise RuntimeError("Encoder produced no bitstream")

            size = result.stat().st_size

            if budget is not None:
                print(f"  {target / 100:.2f} bpp: {size:,} bytes")
                if size > budget:
                    continue

            publish(result, destination, args.force)

            print(f"ENCODED: {destination}")
            print(f"  Size: {size:,} bytes")
            print(f"  BPP: {size * 8 / (width * height):.5f}")
            print(f"  Ratio: {size / source.stat().st_size:.4f}")
            print(f"  Time: {time.perf_counter() - started:.2f} s")
            return

        raise RuntimeError(
            f"No tested bitrate meets the {budget}-byte budget"
        )


def decode_image(source, destination, args, device, env):
    destination.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    fmt = FORMATS[destination.suffix.lower().lstrip(".")]

    with tempfile.TemporaryDirectory(
        prefix="jai-", dir=destination.parent
    ) as tmp:
        tmp = Path(tmp)
        png = tmp / "decoded.png"

        run_codec(
            "src.reco.coders.decoder",
            [source, png], args, device, env
        )

        with Image.open(png) as im:
            im.verify()

        if fmt == "PNG":
            result = png
        else:
            result = tmp / ("decoded" + destination.suffix)
            options = {}
            if fmt in ("JPEG", "WEBP"):
                options["quality"] = args.quality
            if fmt == "JPEG":
                options["subsampling"] = 0

            with Image.open(png) as im:
                im.convert("RGB").save(result, fmt, **options)

        publish(result, destination, args.force)

    print(f"DECODED: {destination}")
    print(f"  Time: {time.perf_counter() - started:.2f} s")


def input_files(args):
    extensions = (
        IMAGE_EXTS if args.command == "encode" else {".jai"}
    )
    p = Path(args.input).expanduser()

    if p.is_file():
        files = [p]
    elif p.is_dir():
        files = list(
            p.rglob("*") if args.recursive else p.glob("*")
        )
    else:
        files = [
            Path(x) for x in glob.glob(
                str(p), recursive=args.recursive
            )
        ]

    files = sorted({
        f.resolve() for f in files
        if f.is_file() and f.suffix.lower() in extensions
    })

    if not files:
        raise RuntimeError("No matching supported input files")

    return files


def output_paths(args, sources):
    if args.output and args.destination:
        raise RuntimeError("Specify output only once")

    explicit = args.output or args.destination
    out = Path(explicit).expanduser().resolve() if explicit else None
    batch = len(sources) > 1 or Path(args.input).is_dir()

    paths = []

    for source in sources:
        if args.command == "encode":
            suffix = ".jai"
        else:
            suffix = "." + (args.format or "png")

        if out is None:
            dest = source.with_suffix(suffix)
        elif batch or out.is_dir() or not out.suffix:
            base = Path(args.input).resolve()
            rel = source.relative_to(base) if base.is_dir() else Path(source.name)
            dest = out / rel.with_suffix(suffix)
        else:
            dest = out

        dest = dest.resolve()

        if args.command == "encode" and dest.suffix.lower() != ".jai":
            raise RuntimeError("Encoded output must use .jai")

        if args.command == "decode":
            ext = dest.suffix.lower().lstrip(".")
            if ext not in FORMATS:
                raise RuntimeError("Unsupported decoded output format")
            if args.format and FORMATS[ext] != FORMATS[args.format]:
                raise RuntimeError("Output extension and --format disagree")

        if dest in sources:
            raise RuntimeError("Output would overwrite an input")

        if dest.exists() and not args.force:
            raise RuntimeError(f"Output exists: {dest}; use --force")

        paths.append(dest)

    if len(set(paths)) != len(paths):
        raise RuntimeError("Multiple inputs produce the same output path")

    return paths


def validate(args):
    if getattr(args, "bpp", None) is not None:
        b = args.bpp
        if not b.is_finite() or b <= 0 or b * 100 != int(b * 100):
            raise RuntimeError("BPP must be positive with at most 2 decimals")

    if getattr(args, "ratio", None) is not None:
        r = args.ratio
        if not r.is_finite() or not (0 < r <= 1):
            raise RuntimeError("Ratio must be greater than 0 and at most 1")

    if not 1 <= getattr(args, "quality", 98) <= 100:
        raise RuntimeError("Quality must be between 1 and 100")


def main():
    argv = sys.argv[1:]
    aliases = {
        "-e": "encode", "--encode": "encode",
        "-d": "decode", "--decode": "decode",
        "-h": "--help"
    }

    if argv:
        argv[0] = aliases.get(argv[0], argv[0])

    args = parser.parse_args(argv)
    validate(args)

    if args.command == "info":
        p = Path(args.input).resolve(strict=True)
        with p.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        print(f"File: {p}")
        print(f"Bytes: {p.stat().st_size:,}")
        print(f"SHA256: {digest}")
        return

    if not REPO.is_dir():
        raise RuntimeError(f"Reference checkout missing: {REPO}")

    device, env = runtime_env(args)

    if args.command == "doctor":
        print(f"CLI: {VERSION}")
        print(f"Python: {sys.version.split()[0]}")
        print(f"Runtime: {sys.executable}")
        print(f"Repository: {REPO}")
        print(f"Selected device: {device}")

        subprocess.run(
            [sys.executable, "-c",
             "import torch; "
             "print('PyTorch:', torch.__version__); "
             "print('HIP:', torch.version.hip); "
             "print('GPU:', torch.cuda.get_device_name(0) "
             "if torch.cuda.is_available() else 'unavailable')"],
            env=env, check=True
        )

        base = REPO / "src/codec/entropy_coding/lib_wrappers"

        for folder, name in [("direct", "ec_direct"), ("mans", "ans")]:
            matches = list((base / folder).glob(name + ".*.pyd"))
            if not matches:
                raise RuntimeError(f"Native extension missing: {name}")
            print(f"Found: {matches[0].name}")

        return

    print(f"Device: {device}")

    # Prevent concurrent CLI instances from modifying shared codec state.
    import msvcrt

    with (ROOT / "cli" / "codec.lock").open("a+b") as lock:
        lock.seek(0, 2)
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)

        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError("Another jai codec job is running")

        try:
            if args.command == "benchmark":
                import numpy as np
                from skimage.metrics import (
                    peak_signal_noise_ratio,
                    structural_similarity
                )

                source = Path(args.input).resolve(strict=True)
                args.force = False
                args.quality = 98

                with tempfile.TemporaryDirectory() as tmp:
                    stream = Path(tmp) / "test.jai"
                    image = Path(tmp) / "test.png"

                    encode_image(source, stream, args, device, env)
                    decode_image(stream, image, args, device, env)

                    a = np.asarray(rgb_image(source))
                    b = np.asarray(rgb_image(image))

                    print("PSNR:", peak_signal_noise_ratio(
                        a, b, data_range=255
                    ))
                    print("SSIM:", structural_similarity(
                        a, b, data_range=255, channel_axis=2
                    ))
                return

            sources = input_files(args)
            destinations = output_paths(args, sources)

            for i, (source, dest) in enumerate(
                zip(sources, destinations), 1
            ):
                print(f"[{i}/{len(sources)}] {source.name}")

                if args.command == "encode":
                    encode_image(source, dest, args, device, env)
                else:
                    decode_image(source, dest, args, device, env)

        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
