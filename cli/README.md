# Native Windows JPEG AI CLI

Experimental version **0.1.1**. The command-line wrapper was tested on a native Windows / AMD ROCm installation on 2026-12-05 (successful local test reported by the operator). The portable launcher and installer below are distribution adaptations; their installation on a fresh machine has not yet been validated.

The CLI calls the external JPEG AI reference encoder and decoder. This repository does not redistribute the upstream codec, model weights, runtime, logs, or generated images.

## Prerequisites

Prepare the patched native reference software and isolated Python environment using the [five-patch series](../patches/upstream/README.md) and [runtime recipe](../patches/windows-rocm/README.md). The tested environment uses Python 3.12, PyTorch 2.9.1 + ROCm 7.2.1, NumPy 1.26.4, Pillow, scikit-image and the MSVC-built entropy extensions. No dependency installation or upstream modification is performed by this CLI installer.

Use this directory layout under a root of your choice:

~~~text
<root>/
  runtime/venv/Scripts/python.exe
  upstream-integration/
  cli/
    jai.py
    jai.cmd
  logs/cli/
~~~

## Install

From a checkout of this tooling repository in Windows PowerShell 5.1 or later:

~~~powershell
$root = Read-Host 'Absolute path to the prepared JPEG AI runtime root'
& .\cli\install.ps1 -Root $root
Get-Command jai
jai --version
jai --help
jai doctor
~~~

The installer copies the wrapper and launcher into the prepared root, then adds that directory to the current user's PATH and the running PowerShell session. It does not need administrator privileges. Existing differing CLI files are protected unless the operator explicitly supplies -Force to the installer. Reopen other sessions to pick up the persistent PATH; SSH service environment inheritance may require a new login or local environment adjustment. No PowerShell profile alias is required.

## Commands

~~~powershell
jai encode input.png output.jai
jai -e input.png -b 0.5
jai --encode input.jpg -r 0.35
jai decode input.jai output.png
jai -d input.jai --format jpg -q 95
jai --decode input.jai -o output.webp
jai -e "*.png" -o encoded
jai -d "*.jai" --format jpg -o decoded
jai -e .\photos --recursive -o encoded -b 0.5
jai info input.jai
jai benchmark input.png -b 0.5
jai doctor
jai --version
jai --help
jai -e --help
jai -d --help
~~~

Quote paths containing spaces and wildcard patterns. A positional destination and -o/--output are alternative forms; use only one.

### Encoding

| Option | Meaning | Default |
|---|---|---|
| -b, --bpp | Target bits per pixel; positive with up to two decimals | 0.5 |
| -r, --ratio | Maximum JAI size as fraction of input file size; mutually exclusive with --bpp | None |
| -p, --profile | simple or high | simple |
| --tools | on or off | off |

Input extensions: PNG, JPG/JPEG, WebP, BMP, TIF/TIFF. The wrapper converts pixels to 8-bit RGB, applies EXIF orientation, and writes a temporary PNG for the reference encoder. Alpha, original metadata and high-bit-depth samples are not preserved. The high profile and all input formats have not been independently regression-tested. Only the resulting JAI size is subject to the ratio budget. The ratio mode tries a discrete descending set of nine target bitrates (1.00 to 0.10 bpp), selects the first fitting result, and fails if none fits; no arbitrary budget is guaranteed. This is not a direct JPEG-bitstream transcode.

### Decoding

| Option | Meaning | Default |
|---|---|---|
| --format | png, jpg/jpeg, webp, bmp, tif/tiff | png unless inferred from explicit output |
| -q, --quality | JPEG/WebP quality from 1 to 100 | 98 |

The reference decoder reconstructs PNG; other formats are written using Pillow. JPEG uses 4:4:4 chroma. Additional lossy output encoding may reduce quality.

### Common options

| Option | Meaning |
|---|---|
| --device auto/gpu/cpu | Probe GPU availability, require GPU, or force CPU; default auto |
| --gpu-id 0 | GPU index 0 only in this version |
| -o, --output | Output path; defaults to a derived name beside the input |
| --recursive | Recurse through input directories; for glob recursion use an explicit recursive pattern |
| -f, --force | Permit replacing existing destinations |
| -v, --verbose | Show complete codec output |

Auto selects GPU when PyTorch reports availability; it is not an automatic retry on GPU execution failure. The runtime environment for each codec subprocess is isolated from other processes, but GPU and memory resources are still shared. GPU enumeration is not evidence of operation-level acceleration.

## Output safety and limitations

### v0.1.1 — Windows ACL inheritance (2026-12-06)

Python temporary directories can have protected NTFS ACLs. Renaming a file directly from such a directory on the same volume may preserve its restrictive ACL, so a successful local encode/decode can produce a file inaccessible to an SMB client. Version 0.1.1 copies the completed bytes into a unique staging file created directly in the destination directory, then renames or replaces that file. This uses the destination directory's normal ACL inheritance without broadening access permissions. Both encode and decode use this common publication path; the existing no-overwrite default is retained. The local SMB visibility issue was resolved according to operator feedback; a comprehensive ACL/force/remote-share regression matrix has not yet been run.

For files created by v0.1.0 with the affected ACL, an authorized administrator can inspect the ACL with `Get-Acl` and, **if the intended policy is to inherit permissions from the parent directory**, reset the ACL of each affected output using `icacls.exe <output-file> /reset`. Do not reset the entire directory or discard intentionally customized permissions.


Results are generated in a temporary directory on the destination volume, copied to a staging file in the destination directory and published by rename after successful codec execution; the decoder additionally checks the PNG with Pillow. The encoder checks that a nonempty bitstream exists, not that every resulting bitstream has been independently decoded. Keep the original images. The wrapper does not automatically delete inputs. Existing destinations are protected by default; with --force, an existing destination outside the current input set can be replaced, including an original image if a matching output name is chosen. Prefer separate output directories.

Batch mode is sequential, rejects colliding destination paths, and stops on an error; prior successful outputs remain. A Windows file lock prevents concurrent CLI instances in the same root from operating on the shared codec checkout. It does not coordinate manual reference-codec invocations or other wrappers. The CLI writes local codec logs under logs/cli; do not publish them without reviewing private path and metadata content. No logs, personal data or machine-specific paths are included here.

The info command reports size and SHA-256, not a parsed codestream header. Benchmark measures a single encode/decode roundtrip and PSNR/SSIM against the RGB raster; it is not a comparative codec benchmark. The wrapper is Windows-specific at this stage. Full format coverage, modern CUDA support, clean runtime installation, cross-platform conformance and operation-level GPU profiling remain open.

See the [research checkpoint](../docs/research/native-windows-rocm-2026-12.md) for codec-level validation.
