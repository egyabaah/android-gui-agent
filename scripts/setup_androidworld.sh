#!/usr/bin/env bash
# One-time live-host setup (Linux x86-64 with KVM): the pinned AndroidWorld checkout, its
# Python 3.11 environment with this package, the Android SDK pieces and a disposable AVD.
# Idempotent: finished steps are detected and skipped. Only the paths below are written.
#
#   AW_HOME       AndroidWorld checkout + venv   (default ~/.local/share/androidworld)
#   ANDROID_HOME  Android SDK                    (default ~/Android/Sdk)
#   AVD_NAME      disposable emulator            (default AgenticTum_Disposable)
set -euo pipefail

AW_REVISION=2dfc5ca3dc590efe9c72ce768f2b04182f2f75c7
AW_HOME=${AW_HOME:-$HOME/.local/share/androidworld}
ANDROID_HOME=${ANDROID_HOME:-$HOME/Android/Sdk}
AVD_NAME=${AVD_NAME:-AgenticTum_Disposable}
IMAGE="system-images;android-33;google_apis;x86_64"
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
VENV="$AW_HOME/venv"

step() { printf '\n==> %s\n' "$*"; }
fail() { printf 'error: %s\n' "$*" >&2; exit 1; }

step "Checking prerequisites"
[ "$(uname -s)" = Linux ] || fail "live runs are set up on Linux only (see docs/setup.md for macOS/Windows)."
[ "$(uname -m)" = x86_64 ] || fail "the x86_64 system image needs an x86-64 host."
[ -r /dev/kvm ] && [ -w /dev/kvm ] || fail "/dev/kvm is not usable: enable virtualization and run 'sudo usermod -aG kvm \$USER', then log in again."
command -v git >/dev/null || fail "git is required."
command -v uv >/dev/null || fail "uv is required: https://docs.astral.sh/uv/getting-started/installation/"

step "Android SDK in $ANDROID_HOME"
sdkmanager="$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager"
avdmanager="$ANDROID_HOME/cmdline-tools/latest/bin/avdmanager"
missing=()
[ -x "$ANDROID_HOME/platform-tools/adb" ] || missing+=("platform-tools")
[ -x "$ANDROID_HOME/emulator/emulator" ] || missing+=("emulator")
[ -d "$ANDROID_HOME/platforms/android-33" ] || missing+=("platforms;android-33")
[ -d "$ANDROID_HOME/system-images/android-33/google_apis/x86_64" ] || missing+=("$IMAGE")
if [ ${#missing[@]} -gt 0 ]; then
  [ -x "$sdkmanager" ] || fail "install the Android command-line tools into $ANDROID_HOME/cmdline-tools/latest first (https://developer.android.com/studio#command-line-tools-only)."
  command -v java >/dev/null || fail "sdkmanager needs Java 17+ (e.g. 'sudo apt install openjdk-17-jre-headless' or 'sudo pacman -S jre17-openjdk')."
  # Not `yes | sdkmanager`: yes dies of SIGPIPE (141) once sdkmanager stops reading, which
  # pipefail turns into a failed setup. Process substitution keeps yes out of the pipeline.
  "$sdkmanager" --sdk_root="$ANDROID_HOME" --licenses >/dev/null < <(yes)
  "$sdkmanager" --sdk_root="$ANDROID_HOME" "${missing[@]}"
else
  echo "already installed"
fi

step "AndroidWorld $AW_REVISION in $AW_HOME/repo"
if [ ! -d "$AW_HOME/repo/.git" ]; then
  mkdir -p "$AW_HOME"
  git clone --quiet https://github.com/google-research/android_world.git "$AW_HOME/repo"
fi
# An interrupted clone leaves .git behind without a usable checkout; do not build on it.
git -C "$AW_HOME/repo" rev-parse HEAD >/dev/null 2>&1 || fail "$AW_HOME/repo is not a complete clone (interrupted earlier?): delete it with 'rm -rf $AW_HOME/repo' and rerun."
if [ "$(git -C "$AW_HOME/repo" rev-parse HEAD)" != "$AW_REVISION" ]; then
  [ -z "$(git -C "$AW_HOME/repo" status --porcelain --untracked-files=no)" ] || fail "$AW_HOME/repo has local changes; refusing to switch revisions."
  git -C "$AW_HOME/repo" fetch --quiet origin
  git -C "$AW_HOME/repo" checkout --quiet "$AW_REVISION"
fi
echo "at $(git -C "$AW_HOME/repo" rev-parse --short HEAD)"

step "Python 3.11 environment in $VENV"
# The install below runs on every invocation on purpose: uv makes it a fast no-op once the
# pinned set is satisfied, and it repairs a partly installed environment.
[ -x "$VENV/bin/python" ] || uv venv --quiet --python 3.11 "$VENV"
uv pip install --quiet --python "$VENV/bin/python" -r "$REPO/requirements/live-linux.txt"
# Editable: the runner checks the installed AndroidWorld commit; this package stays live-edited.
uv pip install --quiet --python "$VENV/bin/python" --no-deps --no-build-isolation -e "$AW_HOME/repo"
uv pip install --quiet --python "$VENV/bin/python" --no-deps -e "$REPO"
"$VENV/bin/python" -c "import android_world, gui_agent; print('android_world and gui_agent import')"

step "Disposable AVD $AVD_NAME (Pixel 6, API 33)"
if "$ANDROID_HOME/emulator/emulator" -list-avds | grep -qx "$AVD_NAME"; then
  echo "already exists"
else
  command -v java >/dev/null || fail "avdmanager needs Java 17+ (see above)."
  echo no | "$avdmanager" create avd --name "$AVD_NAME" --package "$IMAGE" --device pixel_6
fi

cat <<EOF

Done. Next (see docs/setup.md):
  1. Start the emulator and keep it running:
       $ANDROID_HOME/emulator/emulator -avd $AVD_NAME -port 5554 -no-snapshot -grpc localhost:8554 -no-window -no-audio &
  2. Once it has booted, set up the three task apps (one time):
       $VENV/bin/python $REPO/scripts/setup_task_apps.py --adb $ANDROID_HOME/platform-tools/adb
  3. Check the host:
       $VENV/bin/gui-agent doctor --live --adb $ANDROID_HOME/platform-tools/adb
EOF
