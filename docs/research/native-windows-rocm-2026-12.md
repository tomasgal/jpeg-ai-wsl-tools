# Research checkpoint: native Windows and ROCm

**Date:** 2026-12-05  
**Status:** experimental reference-software port; not a production codec, official distribution, or standards-conformance claim.

## Scope and environment

The original WSL/CUDA workflow remains available. This separate experiment targets native Windows 11 x64, PowerShell 5.1, Python 3.12.10, PyTorch 2.9.1+rocm7.2.1, torchvision 0.24.1+rocm7.2.1, NumPy 1.26.4, pybind11 2.13.6, MSVC 14.44 and an AMD Radeon 8060S integrated GPU. The runtime was isolated from other applications. No machine identifiers, private paths, network information, personal images or raw operational logs are included.

Upstream: [JPEG AI reference software](https://gitlab.com/wg1/jpeg-ai/jpeg-ai-reference-software), IS revision `62d466d33668c334b4445384f5e64cf8a1c2616e`. Models obtained through Git LFS. Local port checkpoint: `f44f869` (local reference checkout; not a commit in this repository).

## Porting findings

| Component | Observed issue and experimental remedy |
|---|---|
| Native extensions | Build direct entropy coder and mANS with setuptools/pybind11 and MSVC instead of Linux Makefiles. Provide an MSVC compatibility header for POSIX ssize_t and GCC clzll intrinsic. |
| Bitstream arithmetic | Windows LLP64 makes unsigned long 32-bit. Replace two 1LU shifts with 1ULL in mANS compressor/decompressor. |
| GPU selection | Use PyTorch logical device indices for HIP instead of NVIDIA-specific GPUtil discovery; preserve CPU and existing CUDA branches. |
| Cache serialization | Replace legacy pickle-based torch.load/torch.save for generated entropy tables with a separate NumPy NPZ cache loaded with allow_pickle=False. Preserve the old cache. |
| Factorized probability normalization | Explicitly use int64 in NumPy cumulative sum before scaling probabilities by 255. |
| Dependencies | Use isolated modern runtime; legacy requirements are not installed wholesale. Legacy pynvml 8.0.4 was needed for an existing import; GPU memory profiling was disabled for the smoke tests. |

Critical one-line numerical fix, in `src/codec/entropy_coding/lib_wrappers/mans/custom_prob_wrapper.py`:

```python
pmfs_z_cumsum = np.cumsum(pmfs_z_tensor.cpu().numpy(), axis=1, dtype=np.int64)
```

On the tested Windows/NumPy combination the implicit accumulator was int32, and multiplication by 255 overflowed. Both sides used the same invalid probability tables, so successful process exit and matching table hashes did not guarantee valid decoding. The uncorrected 256 x 256 reconstruction scored PSNR 5.9754 dB and SSIM 0.009198; after correction PSNR was 27.9525 dB and SSIM 0.886464. The issue was isolated through latent control-point hashes, native round-trip tests and traces of the actual entropy inputs.

The [sanitized portable patch and build instructions](../../patches/windows-rocm/README.md) are now published. All six codec-source changes and the MSVC compatibility header match the tested local checkpoint; the build helper has been relocated and its BOM removed. The relocated helper was subsequently built and tested in an independent upstream worktree using the existing isolated Python environment; a fresh runtime installation remains unvalidated. These notes describe the validated experiment, not a released native installer.

## Functional validation

- Native direct entropy, factorized ANS, escape-symbol and SGM tests: 57/57 passed on both GCC/Linux and MSVC/Windows, with 57/57 bitstream SHA-256 matches. Test configurations included 1, 2, 4, 8 and 16 threads.
- 256 x 256 RGB smoke test, simple profile, tools off, target 0.5 bpp: CPU and GPU-requested encoding both produced identical 4,375-byte JAI files (0.53406 bpp).
- All four CPU/GPU-requested encoding and decoding combinations completed. Comparing CPU and GPU decoding of the same stream, six of 196,608 channel samples differed by one 8-bit level; all other samples matched.
- A 2096 x 1400 RGB upstream test photograph also completed encoding and decoding with matching internal MD5 control hashes. The native-resolution reconstructed image had PSNR 29.41665 dB and SSIM 0.935254.
- PyTorch device availability was confirmed, but actual per-operation GPU residency and acceleration have not yet been instrumented. The term GPU-requested describes the selected execution mode, not proof of complete GPU execution.
- Isolated native entropy tests are not proof of complete end-to-end Windows/Linux interoperability or ISO conformance.

## Single-image matched-size comparison

Input: one upstream RGB reference photograph, 2096 x 1400 pixels (2,934,400 pixels), PNG source 4,481,772 bytes. JAI target 0.5 bpp; actual JAI size 193,333 bytes. Reconstructed PNG size 4,651,033 bytes. Relative to the lossless source PNG, JAI is 23.18 times smaller; this is not a matched-quality comparison with a lossy source.

All competing streams were selected as close as possible to the JAI size using a binary search plus neighboring candidates. The size tolerance observed was within +/-2%. PSNR and SSIM were computed on decoded RGB uint8 pixels at full original resolution with data_range=255 and SSIM channel_axis=2 (scikit-image 0.25.2).

| Codec | Parameter | Bytes | bpp | PSNR (dB) | SSIM | Observed encode seconds |
|---|---|---:|---:|---:|---:|---:|
| JPEG AI | simple, tools off; target 0.5 bpp | 193333 | 0.527080 | 29.416648 | 0.935254 | 27.705214 |
| AVIF | quality 44, speed 6, 4:2:0 | 189761 | 0.517342 | 29.047887 | 0.921897 | 0.203623 |
| WebP | quality 22, method 6 | 195118 | 0.531947 | 28.104313 | 0.906876 | 0.801816 |
| JPEG 4:2:0 | quality 17, optimize | 189514 | 0.516668 | 26.695866 | 0.873246 | 0.0098275 |
| JPEG 4:4:4 | quality 15, optimize | 196835 | 0.536628 | 26.561431 | 0.859747 | 0.015186 |
| JPEG 2000 | rate 45.99116, irreversible 9/7 | 191264 | 0.521439 | 25.178959 | 0.797890 | 1.040652 |

Pillow 13.0.0 reported libjpeg-turbo 3.2.0, libwebp 1.6.0, libavif 1.4.2 and OpenJPEG 2.5.4. For JPEG, WebP and AVIF, quality candidates ranged from 1 to 100. JPEG 2000 used 200 geometrically spaced compression rates from 500 to 2. Search assumes approximate monotonicity and does not guarantee a global optimum.

At this operating point JPEG AI ranked first in both metrics. Its PSNR advantage over AVIF was 0.369 dB and over JPEG 4:2:0 was 2.721 dB. AVIF used 1.85% fewer bytes; slower AVIF settings and exact matched-rate interpolation were not tested.

The timings are **observational only**: a separate AI workload was active on the shared system, timing scopes differ between the reference codec and in-memory Pillow encoders, no repeated isolated measurements were taken, and the encoders have different maturity and optimization levels. The 3 MP JPEG AI decode logged 2.117293 seconds excluding separate model loading and output operations. Do not infer a general speed ranking or a hardware speedup factor from these data.

## Follow-up: independent upstream review series (2026-12-05)

The current upstream main revision was checked locally at `4ca364871e341daacc27485896aff720831fccce`, one commit beyond IS. The CDF and shift expressions remained unchanged. Five independent contributions were prepared and validated against that revision.

| Contribution | Local commit | Evidence |
|---|---|---|
| CDF integer overflow | `fb94628` | 819/2048 mismatches before, 0 after (Windows NumPy 1.26.4) |
| LLP64 shift width | `f1a649c` | Baseline compile-time assertion failures; 125/125 corrected shift checks |
| HIP/ROCm discovery | `186cbf8` | 27/27 checks, including one actual AMD GPU discovery; CUDA and multi-GPU cases simulated |
| MSVC build | `24b1f80` | Two native extensions compiled, linked and imported in an independent checkout |
| NPZ cache | `5eb9215` | Bitwise equivalence of four tables; cache generation, reuse and parameter-triggered regeneration |

The integrated branch at local commit `2ff81df` contains all five contributions. All 151 Git LFS objects were restored. MSVC compilation succeeded with zero C4334 warnings; other narrowing warnings remain. The full-resolution GPU-requested encoding and decoding test produced the same 193333-byte JAI bitstream as the earlier IS port (0.5270801526717557 bpp), with matching SHA-256 `5db87a3c9ceb9d38b58e85368fe8f57f3b61e6faf2ff43f400fed504ca99daed`, PSNR 29.416648283652762 dB and SSIM 0.9352541582266826. This is bitstream identity for one image, not proof of general equivalence or pixelwise reconstruction identity.

The [five anonymized upstream patches and standalone regression scripts](../../patches/upstream/README.md) are published for review, with the original diff bodies preserved. An [upstream issue draft](../../patches/upstream/UPSTREAM-ISSUE.md) is prepared; no issue or merge request has been submitted to the official upstream. The existing environment was reused, and GPU execution profiling, complete cross-platform validation and formal conformance remain open.

## Research interpretation and next steps

The experiment establishes feasibility of a modern native Windows port and motivates further rate-distortion experiments. One photograph at one operating point does not establish general codec superiority, preservation suitability, or a recommendation to discard originals. PSNR and SSIM alone do not characterize perceptual quality or archival fidelity.

1. Validate a clean Windows runtime installation; pin and verify dependency sources; separate generated cache and bitrate-matching data from the source checkout. Integrate the published standalone regression reproducers into automated testing where appropriate; seek upstream review of the five independent contributions.
2. Instrument actual GPU execution and memory usage; repeat on several resolutions and validate complete bitstreams across Windows/Linux and CPU/CUDA/HIP.
3. Compare matched quality and matched rate across a diverse corpus, including previously compressed JPEG inputs. Sweep approximately 0.1–2.0 bpp; use PSNR, SSIM, MS-SSIM, perceptual metrics and visual inspection. Test stronger AVIF settings.
4. Benchmark dedicated, resident-but-idle competing model, and concurrent inference conditions separately, with warm/cold repetitions and consistent timing scopes.
5. Investigate larger images, raster-based recompression and eventually latent-domain interfaces. Preserve original images; treat all storage and archive policies as research hypotheses.

Known open robustness issues include unchecked native buffer strides and an uninitialized ANSDecoder pointer before normal initialization. No production or archival deployment is claimed.
