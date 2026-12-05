# Proposed upstream contributions: Windows portability and HIP/ROCm

**Status (2026-12-05):** five locally validated contributions, published for review; not yet submitted to the official upstream or accepted. The upstream is [JPEG AI reference software on GitLab](https://gitlab.com/wg1/jpeg-ai/jpeg-ai-reference-software).

## Independent patches

Each patch was exported from a separate branch based on upstream main at `4ca364871e341daacc27485896aff720831fccce` (one commit after the IS tag). Git mail headers and footer were removed; the diff bodies, including regression scripts, are unchanged. The five stored blob hashes were checked against the sanitized archive. No personal identifiers, private paths, raw logs, images, model weights, caches or compiled binaries are distributed.

| Patch | Local source commit | Observed validation |
|---|---|---|
| [01 – CDF integer overflow](01-cdf-integer-overflow.patch) | `fb94628` | Windows NumPy 1.26.4: 819/2048 incorrect entries before, 0/2048 after; eight synthetic frequency-table cases |
| [02 – LLP64 entropy portability](02-llp64-entropy-portability.patch) | `f1a649c` | MSVC: two upstream compile-time width assertions failed; fixed code passed all 125 isolated shift checks |
| [03 – ROCm device discovery](03-rocm-device-discovery.patch) | `186cbf8` | 26 simulated comparisons/checks plus one actual Radeon 8060S discovery check passed; no physical CUDA or multi-GPU test |
| [04 – Native Windows build](04-native-windows-build.patch) | `24b1f80` | Relocatable helper built and imported both entropy extensions in an independent worktree with an existing Python environment |
| [05 – NPZ entropy cache](05-entropy-cache-npz.patch) | `5eb9215` | Generation, reuse, parameter-triggered rebuild, legacy-cache sentinel and bitwise table equivalence passed |

Patches 01 and 02 are narrowly scoped numerical portability fixes and can be reviewed without adopting Windows or ROCm support. Patch 03 uses PyTorch logical HIP device enumeration without reinterpreting visibility masks; this is a refinement over the earlier IS patch. Patch 04 enables compilation, not full numerical correctness on LLP64 without patches 01 and 02. Patch 05 changes only the generated cache, not the model-checkpoint loading policy.

## Reproduction

Clone the upstream as `origin` and fetch main; use a separate worktree for each patch. For exact reproduction, keep the test baseline `origin/main` at the recorded commit: the ROCm reproducer compares to that ref. If main advances, create a local reference repository or adjust the test baseline explicitly. The commands below assume an existing isolated Python environment as described in the [runtime recipe](../windows-rocm/README.md).

```powershell
git clone https://gitlab.com/wg1/jpeg-ai/jpeg-ai-reference-software.git reference
git clone https://github.com/tomasgal/jpeg-ai-wsl-tools.git tools
$patches = (Resolve-Path .\tools\patches\upstream).Path
Set-Location reference
git fetch origin main
git switch --detach 4ca364871e341daacc27485896aff720831fccce
git apply --check (Join-Path $patches '01-cdf-integer-overflow.patch')
git apply (Join-Path $patches '01-cdf-integer-overflow.patch')
python scripts/test_factorized_cdf.py --ref 4ca364871e341daacc27485896aff720831fccce
# Windows NumPy 1.26.4 baseline: exit 1; other platforms/versions may pass.
python scripts/test_factorized_cdf.py
# Patched: exit 0.
```

For patch 02, run `python scripts/test_mans_shift_width.py --ref 4ca3648` and then without the ref in an x64 MSVC developer command prompt. Baseline fails compilation on LLP64; fixed expressions pass 125 checks. For patch 03, run `python scripts/test_rocm_discovery.py` (physical HIP discovery is optional; the CUDA checks are simulated). For patch 04, run `python port/windows/build_native.py build_ext --build-lib . --build-temp build/native-temp --force` and import the two generated extensions. For patch 05, run `python scripts/test_mans_cache.py`; optionally provide an existing trusted NPZ cache via `--reference-cache`.

The test scripts are standalone reproducers that extract relevant functions or expressions; they are not yet integrated with upstream CI. Do not run Python with optimization disabling assertions.

## Combined integration

The five commits were cherry-picked onto the recorded upstream baseline without conflicts (local integration checkpoint `2ff81df`). All 151 Git LFS objects were restored. MSVC compilation succeeded with zero C4334 warnings. Other narrowing-conversion warnings remain.

For the upstream RGB test photograph (2096 x 1400), simple profile, tools off, target 0.5 bpp, GPU-requested execution on Windows/ROCm, the integrated port and earlier IS port both produced:

- 193333-byte JAI bitstream, 0.5270801526717557 bpp.
- PSNR 29.416648283652762 dB, RGB SSIM 0.9352541582266826.
- SHA-256 `5db87a3c9ceb9d38b58e85368fe8f57f3b61e6faf2ff43f400fed504ca99daed`.

The bitstreams are identical by SHA-256 for this input. Equal quality metrics do not independently prove pixel-by-pixel identity of the reconstructions. The results are from an existing isolated Python 3.12.10 / PyTorch 2.9.1+rocm7.2.1 / NumPy 1.26.4 environment on Windows 11 x64, MSVC 14.44 and Radeon 8060S. GPU enumeration is validated; operation-level GPU residency and acceleration are not yet instrumented. Clean environment installation, physical CUDA and multi-GPU validation, full Windows/Linux bitstream interoperability, malformed-stream robustness and standards conformance remain open. No benchmark superiority claim is made from this single-image check.

See [research checkpoint](../../docs/research/native-windows-rocm-2026-12.md), [upstream issue draft](UPSTREAM-ISSUE.md) and [upstream BSD license notice](../windows-rocm/UPSTREAM-LICENSE.txt).
