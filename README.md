# NOMAD

Navigation & Odometry Mobile Autonomous Demonstrator.

Tracked mobile base for ROS 2 localization and navigation: a Raspberry Pi 5, an LD19 lidar, a DFRobot Devastator chassis, and a Seeed Studio MAKER MDD3A motor driver. Target stack is Ubuntu 26.04 LTS (Resolute) and ROS 2 Lyrical Luth (LTS until May 2031), with `slam_toolbox` and Nav2.

ROS 2 packages are in `ros2_ws/src/` (`nomad_description`, `nomad_motor_driver`, `nomad_bringup`). The Pi image script is `scripts/setup-pi5.sh`. Phase 1 motor commands are capped at 50% duty because the 3S pack is above the motor rating. The motor tests do not need ROS:

```bash
python3 -m pytest ros2_ws/src/nomad_motor_driver/test
```

Owner: [FetaCheese420](https://github.com/FetaCheese420)

Documentation: <https://fetacheese420.github.io/nomad/>

## Preview the docs

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-docs.txt
NO_MKDOCS_2_WARNING=1 mkdocs serve
```

Open <http://127.0.0.1:8000/>.

The same strict build CI runs:

```bash
NO_MKDOCS_2_WARNING=1 mkdocs build --strict
```

`NO_MKDOCS_2_WARNING` silences a Material for MkDocs notice about MkDocs 2. With `--strict`, that notice fails the build.

GitHub Pages deploys from `main` via [`.github/workflows/docs.yml`](.github/workflows/docs.yml). In the repository settings, set Pages to **GitHub Actions**.
