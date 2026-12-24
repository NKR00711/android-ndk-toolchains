# Android NDK toolchains

This repository documents a custom Android NDK **r25b (25.1.8937393)** distribution with OLLVM passes in **Clang 14.0.5**. The packaged compiler runs on **Apple Silicon macOS** and cross-compiles Android native code. An Android `arm64-v8a` shared-library build was verified locally.

## OLLVM passes

Pass each option through Clang with `-mllvm`. The options below are reported by this compiler's `-mllvm --help-hidden` output and were accepted together in an Android ARM64 compile-and-link smoke test.

| Clang arguments | Pass |
| --- | --- |
| `-mllvm -fla` | Control-flow flattening |
| `-mllvm -bcf` | Bogus control flow |
| `-mllvm -sub` | Instruction substitution |
| `-mllvm -split` | Basic-block splitting |
| `-mllvm -sobf` | String obfuscation |

The compiler also lists `-bcf_loop=<count>`, `-bcf_prob=<percent>`, `-sub_loop=<count>`, and `-split_num=<count>`. Pass each tuning option through Clang with its own `-mllvm`.

## Distribution

The macOS ARM64 archive is named `ndk-r25b-ollvm-macos-arm64.tar.gz`. When published, the archive and its SHA-256 checksum belong under [GitHub Releases](https://github.com/NKR00711/android-ndk-toolchains/releases). The archive preserves the NDK's `darwin-x86_64` directory name. The packaged Clang executable is ARM64.

## Licensing

The NDK distribution contains components under their respective upstream licenses. See [NOTICE](NOTICE) and [NOTICE.toolchain](NOTICE.toolchain) for the notices shipped with this local NDK installation. The archive preserves those files. The available installation does not identify the specific OLLVM fork or its source provenance.
