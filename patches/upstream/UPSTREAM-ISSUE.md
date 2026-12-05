# Windows/LLP64 numerical portability fixes and experimental HIP/ROCm support

**Proposed issue title:** Windows/LLP64 numerical portability fixes and experimental HIP/ROCm support

We have experimentally ported the JPEG AI IS reference software to native Windows 11 x64, using Python 3.12.10, NumPy 1.26.4, PyTorch 2.9.1+rocm7.2.1, MSVC 14.44 and an AMD Radeon 8060S integrated GPU. The work was AI-assisted and is offered for technical review.

Two localized numerical portability issues were identified and reproduced:

1. In `CustomProbWrapper.normalize_z`, the implicit NumPy accumulator is int32 on the tested Windows/NumPy configuration. Subsequent CDF scaling by 255 overflows. With an explicit int64 accumulator, the standalone reproducer changes from 819 incorrect entries out of 2048 to zero; for two synthetic frequency tables scaled near 1e9, the original CDF endpoint is 2 instead of 255. This is relevant to the factorized probability model's default frequency scaling.
2. Two mANS bit-shift expressions use `1LU` although the destination is 64-bit. On Windows LLP64, unsigned long is 32-bit and shifts by 32 or more are undefined. Changing the literal to `1ULL` fixes the compile-time width assertions and passes 125 isolated runtime shift checks.

We have prepared five independent patches against upstream main at `4ca364871e341daacc27485896aff720831fccce`:

- [CDF integer overflow fix with reproducer](https://github.com/tomasgal/jpeg-ai-wsl-tools/blob/main/patches/upstream/01-cdf-integer-overflow.patch)
- [LLP64 entropy shift fix with reproducer](https://github.com/tomasgal/jpeg-ai-wsl-tools/blob/main/patches/upstream/02-llp64-entropy-portability.patch)
- [HIP/ROCm logical device discovery](https://github.com/tomasgal/jpeg-ai-wsl-tools/blob/main/patches/upstream/03-rocm-device-discovery.patch)
- [Relocatable native Windows MSVC build helper](https://github.com/tomasgal/jpeg-ai-wsl-tools/blob/main/patches/upstream/04-native-windows-build.patch)
- [NPZ serialization for generated entropy cache](https://github.com/tomasgal/jpeg-ai-wsl-tools/blob/main/patches/upstream/05-entropy-cache-npz.patch)

All five contributions were locally validated in separate worktrees and then integrated. Both native entropy modules compiled and imported; the integrated build produced no C4334 warnings. The HIP discovery reproducer passed 27 checks, including one real AMD device-discovery check; the CUDA/CPU compatibility checks are simulated. The NPZ cache reproducer verified generation, reuse, rebuild on parameter changes, and bitwise table equivalence.

The combined port on the stated upstream revision encoded and decoded a 2096 x 1400 upstream test photograph (simple profile, tools off, target 0.5 bpp, GPU-requested mode). It produced exactly the same 193333-byte JAI bitstream as the earlier IS-based port, verified by SHA-256, with PSNR 29.416648 dB and RGB SSIM 0.935254.

Documentation and reproduction instructions: https://github.com/tomasgal/jpeg-ai-wsl-tools/tree/main/patches/upstream

The first two fixes are independent of any decision to support Windows or ROCm officially. Would maintainers be interested in separate merge requests for those numerical fixes first, followed by the optional portability improvements? We would welcome guidance on test placement and the preferred contribution process.

Limitations: the Windows build uses an existing isolated modern Python environment; clean installation, actual operation-level GPU acceleration, physical CUDA and multi-GPU regression testing, complete Windows/Linux codestream interoperability and formal standards conformance have not been established. The scripts are standalone reproducers, not integrated CI tests. No claim is made that the port is production-ready.
