# JPEG AI WSL Tools

Experimental tools for installing, testing and studying the official JPEG AI reference software. The original workflow targets Windows 11 + WSL2 + Debian or Ubuntu with an NVIDIA GPU; native Windows and ROCm support is a separate research effort.

This repository does **not** contain the JPEG AI reference software itself. The installer clones the official upstream repository from:

```text
https://gitlab.com/wg1/jpeg-ai/jpeg-ai-reference-software.git
```

The workflow is intentionally practical rather than elegant. The current JPEG AI ecosystem is still closer to a research and reference-software environment than to a consumer-ready codec package.

## Project context and research status

This is an experimental project exploring JPEG AI, neural image compression and hardware-assisted reference-software workflows. AI-assisted development has contributed to the scripts, documentation and diagnostic work. The project is not an official JPEG AI distribution or a production-ready archival codec.

### December 2026: native Windows / ROCm research checkpoint

A separate native Windows 11 port of the JPEG AI IS reference software was experimentally validated using Python 3.12, PyTorch 2.9.1, ROCm 7.2.1 and MSVC. The existing WSL tooling remains the documented installation path.

- 57/57 isolated native entropy tests passed on Windows and Linux, including matching bitstreams.
- CPU and GPU-requested modes produced identical JAI bitstreams for a small smoke-test image; cross-decoding differed by at most one 8-bit channel level in six samples.
- A 2.93-megapixel reference photograph was successfully reconstructed. At approximately 0.53 bpp, JPEG AI scored 29.42 dB PSNR and 0.93525 SSIM, ahead of the five tested configurations of JPEG, WebP, AVIF and JPEG 2000 at similar file sizes.
- These are preliminary single-image results. Full cross-platform conformance, GPU profiling, wider rate-distortion evaluation and a reproducible native installer remain open.

See the [anonymized research checkpoint and methodology](docs/research/native-windows-rocm-2026-12.md) and [original IS-based portable patch and runtime recipe](patches/windows-rocm/README.md).

**Upstream review package:** [five independent patches, regression scripts and integration results](patches/upstream/README.md) are now available against upstream main at `4ca3648`. All five were locally validated and integrated; the relocatable build helper compiled both native extensions in a separate checkout with the existing isolated Python environment. The combined port reproduced the earlier 193333-byte JAI bitstream exactly (SHA-256 match) for the 2.93-megapixel test photograph. A [maintainer issue draft](patches/upstream/UPSTREAM-ISSUE.md) is prepared; no official upstream issue or merge request has been submitted. Clean runtime installation and broader hardware/conformance testing remain open.

### Native Windows command-line interface

The experimental [`jai` CLI (v0.1.1)](cli/README.md) provides encoding, decoding, batch conversion, bitrate/size-budget options, diagnostics and single-image roundtrip measurements on top of an existing patched native runtime. Successful local testing was reported on Windows/ROCm. Version 0.1.1 fixes output ACL inheritance for SMB access; see the CLI documentation for details. The portable installer and launcher have not yet been validated on a fresh machine.

```powershell
jai -e input.png -b 0.5
jai -d input.jai --format jpg -q 95
jai --help
```

See the [installation and command reference](cli/README.md).

## What this repository provides

```text
install_jpeg_ai_wsl.sh              Install dependencies, Miniconda, and JPEG AI reference software
scripts/smoke_test.sh               Create a tiny PNG and test encode/decode
scripts/jpg2jai_35.sh               Convert a JPEG or other image to JAI with a 35 percent size budget
cli/                              Native Windows CLI, launcher, installer and command reference
docs/blog_section_installation.md   Blog-style explanation of the installation workflow
docs/troubleshooting.md             Notes for common WSL, CUDA, Conda, and PyTorch issues
examples/test_64/                   Minimal PNG, JAI, and reconstructed PNG example
```

## Architecture and data flow

This repository contains tooling, patch files and research documentation. The codec implementation and model weights remain in a separate checkout of the official JPEG AI reference software on GitLab. Two execution paths are currently documented: the original WSL2/NVIDIA workflow and an experimentally validated native Windows port.

### Repository and runtime architecture

```mermaid
flowchart TD
    UP["Official JPEG AI reference software<br/>GitLab + Git LFS"]
    subgraph TOOLS["This repository: tooling and research"]
        direction TB
        INSTALL["Legacy WSL installer"]
        SCRIPTS["WSL smoke test and 35% wrapper"]
        PATCH["Five independent upstream patches<br/>CDF · LLP64 · HIP · MSVC · NPZ"]
        DOC["Runtime recipe and research documentation"]
        CLI["Native Windows jai CLI<br/>encode / decode / batch / diagnostics"]
    end
    subgraph LEGACY["Original WSL2 path"]
        direction TB
        LINUX["Debian / Ubuntu + NVIDIA CUDA"]
        ENV["Legacy Conda environment<br/>Python 3.7 / PyTorch 1.10.2"]
        WSLREF["External upstream checkout"]
        LINUX --> ENV
        ENV --> WSLREF
    end
    subgraph NATIVE["Experimental native Windows x64 path"]
        direction TB
        REF["External upstream checkout<br/>main 4ca3648 + five patches"]
        PY["Isolated Python 3.12 environment<br/>PyTorch 2.9.1 + ROCm 7.2.1"]
        BUILD["MSVC + pybind11 build"]
        ENTROPY["Native entropy modules<br/>ec_direct / mANS"]
        CACHE["Generated NPZ entropy cache"]
        CODEC["Reference encoder / decoder"]
        CPU["CPU mode"]
        HIP["AMD HIP/ROCm mode<br/>GPU-requested execution"]
        REF --> BUILD --> ENTROPY --> CODEC
        REF --> CODEC
        PY --> CODEC
        CACHE <--> CODEC
        CPU --> CODEC
        HIP --> CODEC
    end
    UP --> WSLREF
    UP --> REF
    INSTALL --> ENV
    SCRIPTS --> WSLREF
    PATCH --> REF
    DOC -.-> PY
    CLI --> CODEC
    WSLREF --> WOUT["WSL test / wrapper outputs"]
    CODEC --> NOUT["JAI bitstream / reconstructed image"]
    PATCH -.-> TESTS["Standalone regression reproducers"]
    NOUT --> VALID["Integration validation<br/>SHA-256 · PSNR · SSIM"]
    TESTS --> VALID
```

The native Windows path is a **research port**, not an automated installer or a separate codec implementation. The five patch files introduce the portable build helper, device-discovery logic, numerical fixes and generated cache format in the external checkout. CPU and GPU-requested encoding/decoding were validated on the original IS-based port; the combined patch series on the later upstream baseline reproduced the same bitstream for the 2.93-megapixel reference photograph. Operation-level GPU acceleration, a fresh runtime installation, physical CUDA regression testing on the modern runtime and general conformance remain open.

See the [independent patches and regression results](patches/upstream/README.md), [native runtime recipe](patches/windows-rocm/README.md) and [research checkpoint](docs/research/native-windows-rocm-2026-12.md). The earlier IS-based aggregate patch and the newer five-patch series are alternative patch sets, not sequential installation steps.

### Original WSL2 smoke test and raster conversion

The existing WSL shell scripts retain their original workflow:

```mermaid
flowchart TD
    WIN["Windows NVIDIA driver + WSL2<br/>Debian / Ubuntu"] --> INSTALL["install_jpeg_ai_wsl.sh"]
    INSTALL --> ENV["Miniconda environment<br/>jpeg_ai_vm"]
    INSTALL --> UPSTREAM["Official JPEG AI reference software<br/>external GitLab checkout"]

    ENV --> SMOKE["scripts/smoke_test.sh"]
    UPSTREAM -.-> SMOKE
    SMOKE --> SYN["Synthetic 64x64 PNG"]
    SYN --> ENC["Reference encoder"]
    ENC --> TESTJAI["test_64.jai"]
    TESTJAI --> DEC["Reference decoder"]
    DEC --> TESTPNG["Reconstructed test PNG"]

    ENV --> WRAP["scripts/jpg2jai_35.sh"]
    UPSTREAM -.-> WRAP
    INPUT["Source JPEG or other supported image"] --> RASTER["Decode pixels to RGB PNG"]
    RASTER --> WRAP
    WRAP --> TRY["Encode with descending BPP candidates"]
    TRY --> FIT{"JAI size <= 35%<br/>of original input bytes?"}
    FIT -->|"No; candidates remain"| TRY
    FIT -->|"No; none remain"| FAIL["Exit 2: no fitting candidate"]
    FIT -->|"Yes"| RESULT["Selected .jai"]
    RESULT --> RECON["Reference decoder: reconstructed PNG"]
    RECON --> JPG["High-quality reconstructed JPEG"]
```

The conversion path is **raster-based**: it decodes the source image to RGB PNG before JPEG AI encoding; it does not directly transcode an existing JPEG bitstream. The **35% budget applies only to the `.jai` codestream**, not to the reconstructed PNG or JPEG. When no tested BPP setting fits, the wrapper exits without a selected compliant result. The smoke test checks encoder/decoder execution, **not** perceptual quality or a compression-performance guarantee.

Implementation: [installer](install_jpeg_ai_wsl.sh), [smoke test](scripts/smoke_test.sh), [35% wrapper](scripts/jpg2jai_35.sh). See [troubleshooting](docs/troubleshooting.md) for CUDA/WSL/Conda compatibility and recovery notes.

## Expected environment

This workflow was prepared for:

```text
Windows 11
WSL2
Debian or Ubuntu inside WSL
NVIDIA GPU visible from WSL through nvidia-smi
Miniconda-based Python environment
```

It has been shaped around an NVIDIA RTX/A1000-class WSL setup, but it is not specific to that exact GPU model. The important condition is that CUDA is visible inside WSL.

Before running the installer, check from Windows PowerShell:

```powershell
wsl -l -v
```

The Linux distribution should be WSL version 2.

Then check inside WSL:

```bash
nvidia-smi
```

If `nvidia-smi` works inside WSL, the GPU layer is probably ready.

## Quick start

Clone this repository inside WSL:

```bash
git clone https://github.com/tomasgal/jpeg-ai-wsl-tools.git
cd jpeg-ai-wsl-tools
```

Run the installer:

```bash
chmod +x install_jpeg_ai_wsl.sh
./install_jpeg_ai_wsl.sh
```

After installation, run the smoke test:

```bash
bash scripts/smoke_test.sh
```

If the smoke test succeeds, the official JPEG AI reference software should be available at:

```text
~/jpeg-ai-reference-software
```

## Convert a JPEG-like input to JAI with a 35 percent budget

The official reference encoder expects PNG input. The wrapper script therefore converts the input image to a PNG raster first, encodes that PNG to `.jai`, decodes it back to PNG, and also produces a distribution-friendly reconstructed JPEG.

Copy or place your image in the JPEG AI reference repository, for example:

```bash
cp ~/Pictures/001.jpg ~/jpeg-ai-reference-software/
cd ~/jpeg-ai-reference-software
```

Then run:

```bash
~/jpeg-ai-wsl-tools/scripts/jpg2jai_35.sh 001.jpg
```

Outputs are written to:

```text
~/jpeg-ai-reference-software/out
```

Typical outputs:

```text
001_ratio0_35_bppXX.jai
001_ratio0_35_bppXX_reconstructed.png
001_ratio0_35_bppXX_reconstructed.jpg
```

The script searches from higher to lower quality and chooses the first setting whose `.jai` file fits within 35 percent of the original input file size.

## Included test image example

The repository includes a tiny 64 x 64 smoke-test example in:

```text
examples/test_64/
```

It contains three files:

```text
test_64.png          Original synthetic PNG input generated by scripts/smoke_test.sh
test_64.jai          JPEG AI encoded file produced from the PNG input
test_64_decoded.png  PNG reconstructed by the JPEG AI reference decoder
```

Original synthetic PNG input:

![Original synthetic PNG input](examples/test_64/test_64.png)

Reconstructed PNG output after JPEG AI decoding:

![Reconstructed PNG output](examples/test_64/test_64_decoded.png)

The encoded `.jai` file is included as a binary JPEG AI codestream:

[`test_64.jai`](examples/test_64/test_64.jai)

The original PNG is a simple synthetic RGB gradient. It is deliberately small and visually simple, because its purpose is not to demonstrate compression quality. Its purpose is to provide a minimal known-good example of the reference workflow: PNG input, JAI codestream, and reconstructed PNG output.

The same files can be recreated locally after installation by running:

```bash
bash scripts/smoke_test.sh
```

The recreated files will appear in the upstream JPEG AI reference directory:

```text
~/jpeg-ai-reference-software
```

## Important limitation

This workflow does not directly recompress the original JPEG bitstream into JPEG AI. It converts the image to a PNG raster first, because the reference encoder expects PNG input. This is technically correct for the current reference workflow, but it also means that results should be interpreted carefully when comparing against highly optimized mobile JPEG files.

## License note

This repository contains helper scripts only. The upstream JPEG AI reference software is governed by its own licensing and distribution terms.
