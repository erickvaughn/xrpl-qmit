#!/usr/bin/env bash
# Run from the QMIT checkout in the pinned XRPLF build container.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PIN=53ec2bd9d3279ec8a7704c1c4350f1439be11ac6
SOURCE="${ROOT}/native-work/rippled"
LOGS="${ROOT}/native-results"
JOBS="${QMIT_BUILD_JOBS:-3}"
mkdir -p "${LOGS}"
exec > >(tee "${LOGS}/runner.log") 2>&1

export CC=clang CXX=clang++
export CONAN_HOME="${ROOT}/native-work/conan"
mkdir -p "${CONAN_HOME}"
if [[ ! -d "${SOURCE}/.git" ]]; then
    git clone --no-checkout --filter=blob:none https://github.com/XRPLF/rippled.git "${SOURCE}"
fi
cd "${SOURCE}"
git checkout --detach "${PIN}"
test "$(git rev-parse HEAD)" = "${PIN}"
test -z "$(git status --porcelain --untracked-files=no)"
{
    git rev-parse HEAD
    uname -a
    clang++ --version
    cmake --version
    conan --version
    sha256sum conan.lock "${ROOT}/native/paychan-key-rotation.patch"
    printf 'Compiler: clang; C++23; Release; xrpld=ON; tests=ON; rust=OFF; jobs=%s\n' "${JOBS}"
    printf 'Baseline: unmodified PayChan suite. Added test: testableAmendments(), with fixCleanup3_2_0 OFF and ON.\n'
} | tee "${LOGS}/environment.txt"
cp include/xrpl/protocol/detail/features.macro "${LOGS}/features.macro"
./conan/init.sh
conan profile show --profile:all ci > "${LOGS}/conan-profile.txt"
conan install . --profile:all ci --build=missing \
    --options:host='&:tests=True' --options:host='&:xrpld=True' \
    --settings:all build_type=Release --conf:all tools.build:jobs="${JOBS}" \
    --format=json > "${LOGS}/conan-graph.json"
cmake -S . -B build -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE=build/generators/conan_toolchain.cmake \
    -DCMAKE_BUILD_TYPE=Release -Dxrpld=ON -Dtests=ON -Drust=OFF
cmake --build build --target xrpld --parallel "${JOBS}" 2>&1 | tee "${LOGS}/baseline-build.log"
build/xrpld --unittest=xrpl.app.PayChan --unittest-jobs=1 2>&1 | tee "${LOGS}/baseline-paychan.log"
printf 'PASS\n' > "${LOGS}/baseline.status"
git apply --check "${ROOT}/native/paychan-key-rotation.patch"
git apply "${ROOT}/native/paychan-key-rotation.patch"
clang-format --dry-run --Werror src/test/app/PayChan_test.cpp
git diff --check
cmake --build build --target xrpld --parallel "${JOBS}" 2>&1 | tee "${LOGS}/patched-build.log"
build/xrpld --unittest=xrpl.app.PayChan --unittest-jobs=1 2>&1 | tee "${LOGS}/patched-paychan.log"
printf 'PASS\n' > "${LOGS}/patched.status"
git diff -- src/test/app/PayChan_test.cpp > "${LOGS}/tested.patch"
