# Experimental native Windows / ROCm patch

This is a research port, not an official JPEG AI distribution or a production installer.

## Provenance and scope

- Upstream [JPEG AI reference software](https://gitlab.com/wg1/jpeg-ai/jpeg-ai-reference-software), IS commit `62d466d33668c334b4445384f5e64cf8a1c2616e`.
- Derived from the tested local checkpoint `f44f869` (8 files, 94 insertions, 7 deletions).
- [Portable patch](jpeg-ai-is-windows-rocm.patch): all six codec-source changes and the MSVC compatibility header are unchanged from the local checkpoint. The build helper removes two absolute path dependencies by resolving the checkout root and header relative to its own location; its UTF-8 BOM is removed. Git-format mail metadata is omitted. No private paths, identity fields, test images, model weights, generated caches or binaries are distributed.
- Patch syntax and Python build-helper syntax were checked. The same relocated helper subsequently built and imported both native extensions in a separate upstream worktree using the existing isolated Python environment. Clean runtime installation has not yet been validated. The measured IS results belong to the original local checkpoint.
- For the newer upstream main baseline, prefer the [five independent reviewed patches, regression reproducers and integration results](../upstream/README.md). That series includes a refinement of HIP device selection and a cache docstring correction. Do not apply both patch sets to the same checkout.
- [Experimental results and limitations](../../docs/research/native-windows-rocm-2026-12.md).

## Licensing

The [included notice](UPSTREAM-LICENSE.txt) reproduces the BSD 3-Clause license text obtained directly from the pinned IS revision with `git show IS:LICENSE` on 2026-12-05, including the ITU/ISO/IEC copyright for 2010–2026. Preserve any applicable file-level notices; upstream terms and third-party rights prevail. This patch does not grant patent or other third-party rights.

## Apply to a fresh checkout

In Windows PowerShell, with Git and Git LFS installed, choose a working directory with sufficient storage. Obtain the upstream software directly; do not copy model files from this project.

```powershell
git clone https://github.com/tomasgal/jpeg-ai-wsl-tools.git
git clone https://gitlab.com/wg1/jpeg-ai/jpeg-ai-reference-software.git reference
$patch = (Resolve-Path .\jpeg-ai-wsl-tools\patches\windows-rocm\jpeg-ai-is-windows-rocm.patch).Path
Set-Location reference
git checkout --detach 62d466d33668c334b4445384f5e64cf8a1c2616e
git lfs install --local
git lfs pull
Get-Content LICENSE
git status --short
git apply --check $patch
if ($LASTEXITCODE -ne 0) { throw "Patch does not match the upstream checkout" }
git apply $patch
if ($LASTEXITCODE -ne 0) { throw "Patch application failed" }
git diff --check
```

## Isolated runtime and native build

The measured configuration used Windows 11 x64, Python 3.12.10, Visual Studio 2022 Build Tools (MSVC 14.44, Windows SDK 10.0.26100.0), AMD Radeon 8060S, and compatible AMD Windows drivers. Install the C++ desktop workload before building. Do not install the legacy upstream requirements wholesale or modify unrelated Python environments.

The following records the tested installation components; it is a manual recipe, not a validated clean-room installer. Use Python 3.12 x64 and a compatible ROCm GPU. ROCm wheel availability and support depend on hardware and driver versions.

```powershell
py -3.12 -m venv .venv
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $python -m pip install setuptools==84.2.1 wheel==0.48.0 packaging==26.4 pybind11==2.13.6

$rocm = 'https://repo.radeon.com/rocm/windows/rocm-rel-7.2.1/'
$packages = @(
    ($rocm + 'rocm_sdk_core-7.2.1-py3-none-win_amd64.whl')
    ($rocm + 'rocm_sdk_devel-7.2.1-py3-none-win_amd64.whl')
    ($rocm + 'rocm_sdk_libraries_custom-7.2.1-py3-none-win_amd64.whl')
    ($rocm + 'rocm-7.2.1.tar.gz')
    ($rocm + 'torch-2.9.1%2Brocm7.2.1-cp312-cp312-win_amd64.whl')
    ($rocm + 'torchvision-0.24.1%2Brocm7.2.1-cp312-cp312-win_amd64.whl')
)
& $python -m pip install @packages

@(
    'torch==2.9.1+rocm7.2.1'
    'torchvision==0.24.1+rocm7.2.1'
    'numpy==1.26.4'
) | Set-Content .\constraints.txt -Encoding ASCII

& $python -m pip install -c .\constraints.txt numpy==1.26.4 opencv-python==4.11.0.86 scipy==1.17.1 pillow==13.0.0 addict==2.4.0 attrs==26.1.0 einops==0.8.2 fsspec==2026.9.0 GPUtil==1.4.0 psutil==7.2.2 prettytable==3.19.0 commentjson==0.9.0 pytorch-msssim==1.0.0 ptflops==0.6.5 pandas==2.3.3 scikit-image==0.25.2 scikit-learn==1.7.2 openpyxl==3.1.5 pyrtools==1.2.0 bjontegaard==1.3.0 lightgbm==4.7.0 decorator==5.3.2 pynvml==8.0.4
& $python -m pip check
& $python -c "import torch; print(torch.__version__, torch.version.hip); print(torch.cuda.is_available())"

& $python .\port\windows\build_native.py build_ext --build-lib . --build-temp .\build\native-temp --force
if ($LASTEXITCODE -ne 0) { throw "Native build failed" }
```

The build produces two CPython native extensions inside the upstream package. Legacy pynvml is retained only for an existing import; NVIDIA-specific GPU memory profiling is disabled during these experiments.

## Minimal full-resolution functional experiment

Use the upstream test photograph or an RGB PNG you have permission to use. Write all experiment outputs outside the repository. The simple profile with tools off was used at a target of 0.5 bpp (CLI value 50). PowerShell 5.1 argument arrays preserve dotted CLI option names.

```powershell
$work = Join-Path (Split-Path (Get-Location).Path -Parent) 'jpeg-ai-experiment'
New-Item -ItemType Directory -Force $work | Out-Null
Copy-Item .\data\test\00001_TE_2096x1400_8bit_sRGB.png (Join-Path $work 'input.png')
$inputPng = Join-Path $work 'input.png'
$stream = Join-Path $work 'output.jai'
$outputPng = Join-Path $work 'decoded.png'

$env:CUDA_VISIBLE_DEVICES = '0'
$enc = @('-m','src.reco.coders.encoder',$inputPng,$stream,'--device','gpu','--cfg','cfg/tools_off.json','cfg/profiles/simple.json','--set_target_bpp','50','-Profilers.gpu_memory_usage','0')
& $python @enc
if ($LASTEXITCODE -ne 0) { throw "Encode failed" }
$dec = @('-m','src.reco.coders.decoder',$stream,$outputPng,'--device','gpu','-Profilers.gpu_memory_usage','0')
& $python @dec
if ($LASTEXITCODE -ne 0) { throw "Decode failed" }
Get-Item $inputPng,$stream,$outputPng | Select-Object Name,Length
```

For a separate CPU-requested test use a fresh shell with both `HIP_VISIBLE_DEVICES=-1` and `CUDA_VISIBLE_DEVICES=-1`, verify PyTorch reports no GPU available, and replace the device arguments with `cpu`. Use distinct output names. Do not change global device settings.

Evaluate the decoded image at original resolution and compare internal control hashes; exit code zero alone is insufficient. The current patch generates `cache-v2.npz` and may modify the upstream bitrate-matching data during execution. Do not commit generated artifacts. Full GPU instrumentation, repeatable installation, malformed-stream robustness, complete cross-platform conformance and multi-image benchmarking remain research tasks.
