# NOMAD

Navigation & Odometry Mobile Autonomous Demonstrator.

Tracked mobile base for ROS 2 localization and navigation: a Raspberry Pi 5, an LD19 lidar, a DFRobot Devastator chassis, and a Seeed Studio MAKER MDD3A motor driver. Target stack is Ubuntu 26.04 LTS (Resolute) and ROS 2 Lyrical Luth (LTS until May 2031), with `slam_toolbox` and Nav2.

ROS 2 packages are in `ros2_ws/src/` (`nomad_description`, `nomad_motor_driver`, `nomad_bringup`). The Pi image script is `scripts/setup-pi5.sh`. Phase 1 motor commands are capped at 50% duty because the 3S pack is above the motor rating. The motor tests do not need ROS:

```bash
python3 -m pytest ros2_ws/src/nomad_motor_driver/test
```

Owner: [FetaCheese420](https://github.com/FetaCheese420)

Broken external link for the CI proof: <https://example.invalid/nomad-ci-proof>

Documentation: <https://fetacheese420.github.io/nomad/>

## Preview the docs

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-docs.txt
zensical serve
```

Open <http://127.0.0.1:8000/>.

GitHub Pages publishes the Zensical build from `mkdocs.yml`. The same strict build CI runs:

```bash
zensical build --strict
```

`zensical build --strict` exits non-zero when validation finds a broken link, a missing image, or another issue. Without `--strict`, those stay warnings and the build still exits 0.

MkDocs stays a compatibility check until Zensical is stable. `NO_MKDOCS_2_WARNING=1` only mutes Material's MkDocs 2.0 banner. `--strict` still fails on every real build warning.

```bash
NO_MKDOCS_2_WARNING=1 mkdocs build --strict
```

GitHub Pages deploys from `main` via [`.github/workflows/ci.yml`](.github/workflows/ci.yml), and only after every check below has passed. In the repository settings, set Pages to **GitHub Actions**.

## Checks

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every pull request, on pushes to `main`, and on `workflow_dispatch`. A failure names the file, the line, and the reason. Deploy runs only for a push to `main`.

`ros:lyrical` is the official image. It is Ubuntu 26.04.1 LTS (Resolute) with ROS 2 Lyrical (`ROS_DISTRO=lyrical`).

Mark these status checks required in branch protection. Do not mark `deploy` required: it is skipped on pull requests, so a required `deploy` check would block them.

- `ci / zensical`
- `ci / mkdocs`
- `ci / links`
- `ci / ros`
- `ci / urdf`
- `ci / launch`
- `ci / params`
- `ci / ruff`
- `ci / shellcheck`
- `ci / yamllint`
- `ci / actionlint`

Reproduce each job from the repository root.

`ci / zensical` and `ci / mkdocs`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-docs.txt
zensical build --strict
NO_MKDOCS_2_WARNING=1 mkdocs build --strict
```

`ci / links` uses [lychee-action](https://github.com/lycheeverse/lychee-action). It checks `http` and `https` URLs, retries, and accepts 200-299 and HTTP 429. Loopback URLs are excluded. `www.raspberrypi.com` is excluded because it returns 403 to link checkers. Internal links are the strict builds above.

```bash
docker run --rm -v "$PWD":/work -w /work lycheeverse/lychee \
  --no-progress --max-retries 6 --retry-wait-time 2 --accept 200..=299,429 \
  --exclude-loopback --exclude '^https://www\.raspberrypi\.com/' \
  --scheme http --scheme https .
```

`ci / ros` builds in `ros:lyrical`, then runs `colcon test` and `colcon test-result --verbose`. `PYTHONWARNINGS=error` is not set: colcon executes `setup.py`, and setuptools emits deprecation warnings from its own submodules. The Python gates are ruff and the ament linters. The 23 motor tests run here, plus `ament_copyright`, `ament_flake8`, `ament_pep257`, and `ament_xmllint`. A skipped test fails the job. On a machine without those ament packages, `pytest` skips only the linter modules.

```bash
docker run --rm -v "$PWD":/ws -w /ws ros:lyrical bash -lc '
set -euo pipefail
set +u
source /opt/ros/lyrical/setup.bash
set -u
apt-get update
rosdep update
rosdep install --from-paths ros2_ws/src --ignore-src -y --rosdistro lyrical
cd ros2_ws
colcon build --event-handlers console_direct+ --symlink-install
colcon test --event-handlers console_direct+ --python-testing pytest
colcon test-result --verbose
'
```

`ci / urdf`:

```bash
docker run --rm -v "$PWD":/ws -w /ws ros:lyrical bash -lc '
set -euo pipefail
apt-get update
apt-get install -y ros-lyrical-xacro
set +u
source /opt/ros/lyrical/setup.bash
set -u
bash scripts/check_urdf.sh ros2_ws/src/nomad_description/urdf/nomad.urdf.xacro
'
```

`ci / launch` builds the workspace, then `ros2 launch --show-args` on both launch files. `slam_toolbox` is skipped in this job because `--show-args` does not start it. The `ros` job still installs it.

`ci / params`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-ci.txt
python3 scripts/check_params.py
```

`ci / ruff`, `ci / shellcheck`, `ci / yamllint`, and `ci / actionlint`:

```bash
pip install -r requirements-ci.txt
ruff check --output-format=github .
ruff format --check .
shellcheck -f gcc scripts/setup-pi5.sh scripts/gate.sh \
  scripts/check_urdf.sh scripts/check_launch.sh
yamllint -f parsable .github mkdocs.yml ros2_ws/src/nomad_bringup/config
actionlint -color
```

The motor tests alone, without the container:

```bash
python3 -m pytest ros2_ws/src/nomad_motor_driver/test
```
