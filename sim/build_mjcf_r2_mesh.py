"""Generate high-detail MuJoCo 4.2.0 MJCF mounting ALL 44 real R2 CAD STL meshes.

Visual layer: 44 color-coded real B-Rep STEP->STL meshes from `cad/workspace/gate02_r2/step/`
              with translucent torso/skull shells so internal gears, battery, PCB, servos,
              and closed-loop 2-RUS pushrods are clearly visible during real-time simulation.
Physics layer: Fast primitive collision shapes + exact R2 verified total mass (0.878 kg)
               + explicit closed-loop <connect> constraints (NO fake head servo!).
"""

from __future__ import annotations

from pathlib import Path

MESH_GROUPS = {
    "torso": {
        "origin": (0.0, 0.0, 0.0),
        "parts": [
            ("01_yaw_seat", "mat_pa12_dark"),
            ("02_outer_keeper", "mat_alu"),
            ("03_bearing_REF", "mat_steel"),
            ("07_yaw_24T", "mat_pom_gear"),
            ("18_base_plate", "mat_pa12_dark"),
            ("18a_ballast", "mat_ballast"),
            ("18b_mat", "mat_silicone"),
            ("18c_power_tray", "mat_pa12"),
            ("19_torso_front", "mat_shell_glass"),
            ("20_torso_rear", "mat_shell_glass"),
            ("21_yaw_servo_mount", "mat_pa12_dark"),
            ("25a_yaw_REF", "mat_servo_sts"),
            ("26_battery_REF", "mat_battery"),
            ("27_pcb_REF", "mat_pcb"),
        ],
    },
    "yaw_platform": {
        "origin": (0.0, 0.0, 0.055),
        "parts": [
            ("04_hollow_table", "mat_alu"),
            ("05_inner_spacer", "mat_steel"),
            ("06_yaw_36T", "mat_pom_gear"),
            ("08_lower_yoke", "mat_pa12_dark"),
            ("09_cross", "mat_brass"),
            ("22_tilt_adapter_L", "mat_pa12_dark"),
            ("22_tilt_adapter_R", "mat_pa12_dark"),
            ("25b_tilt_L_REF", "mat_servo_sts"),
            ("25c_tilt_R_REF", "mat_servo_sts"),
        ],
    },
    "head": {
        "origin": (0.0, 0.0, 0.118),
        "parts": [
            ("10_upper_yoke", "mat_pa12_dark"),
            ("13_skull_front", "mat_shell_glass"),
            ("14_skull_rear", "mat_shell_glass"),
            ("15_ear_L", "mat_pa12_dark"),
            ("15_ear_R", "mat_pa12_dark"),
            ("25d_ear_L_REF", "mat_servo_scs"),
            ("25e_ear_R_REF", "mat_servo_scs"),
        ],
    },
    "horn_left": {
        "origin": (-0.002, 0.018, 0.074),
        "parts": [("12_horn_L", "mat_alu_blue")],
    },
    "horn_right": {
        "origin": (-0.002, -0.018, 0.074),
        "parts": [("12_horn_R", "mat_alu_blue")],
    },
    "rod_left": {
        "origin": (0.018, 0.018, 0.074),
        "parts": [
            ("11_rod_L", "mat_rod_red"),
            ("16_eye_L_high_REF", "mat_steel"),
            ("16_eye_L_low_REF", "mat_steel"),
            ("17_ball_L_high_REF", "mat_brass"),
            ("17_ball_L_low_REF", "mat_brass"),
        ],
    },
    "rod_right": {
        "origin": (0.018, -0.018, 0.074),
        "parts": [
            ("11_rod_R", "mat_rod_red"),
            ("16_eye_R_high_REF", "mat_steel"),
            ("16_eye_R_low_REF", "mat_steel"),
            ("17_ball_R_high_REF", "mat_brass"),
            ("17_ball_R_low_REF", "mat_brass"),
        ],
    },
    "ear_left": {
        "origin": (0.0, 0.056, 0.154),
        "parts": [("23_ear_spine_L", "mat_tpu_ear")],
    },
    "ear_right": {
        "origin": (0.0, -0.056, 0.154),
        "parts": [("24_ear_spine_R", "mat_tpu_ear")],
    },
}


def geoms_for(group_name: str, indent: str) -> str:
    cfg = MESH_GROUPS[group_name]
    ox, oy, oz = cfg["origin"]
    lines = []
    for stem, mat in cfg["parts"]:
        lines.append(
            f'{indent}<geom name="vis_{stem}" type="mesh" mesh="m_{stem}" '
            f'pos="{-ox:.4f} {-oy:.4f} {-oz:.4f}" material="{mat}" contype="0" conaffinity="0"/>'
        )
    return "\n".join(lines)


def build_xml(free_base: bool = False) -> str:
    mesh_assets = []
    for cfg in MESH_GROUPS.values():
        for stem, _ in cfg["parts"]:
            mesh_assets.append(f'    <mesh name="m_{stem}" file="meshes_r2/{stem}.stl" scale="0.001 0.001 0.001"/>')
    assets_str = "\n".join(mesh_assets)
    free_xml = '<freejoint name="base_free"/>' if free_base else ""

    return f"""<mujoco model="cinnamoroll_r2_cad_5dof">
  <compiler angle="radian" coordinate="local" inertiafromgeom="false"/>
  <option timestep="0.002" gravity="0 0 -9.81" integrator="implicitfast" solver="Newton" iterations="80" tolerance="1e-10"/>

  <visual>
    <global offwidth="1280" offheight="720"/>
    <headlight ambient="0.35 0.35 0.38" diffuse="0.75 0.75 0.78" specular="0.3 0.3 0.3"/>
  </visual>

  <default>
    <equality solref="0.002 1" solimp="0.99 0.999 0.0005 0.5 2"/>
    <geom contype="1" conaffinity="1" condim="3" friction="0.60 0.005 0.0001"/>
    <joint armature="0.00015" damping="0.002"/>
  </default>

  <asset>
    <texture name="grid" type="2d" builtin="checker" width="512" height="512" rgb1="0.93 0.95 0.98" rgb2="0.86 0.89 0.94"/>
    <material name="desk_mat" texture="grid" texrepeat="8 8" reflectance="0.08"/>
    <material name="mat_shell_glass" rgba="0.95 0.97 1.00 0.32" roughness="0.35"/>
    <material name="mat_pa12" rgba="0.82 0.84 0.87 1.0" roughness="0.6"/>
    <material name="mat_pa12_dark" rgba="0.32 0.36 0.42 1.0" roughness="0.55"/>
    <material name="mat_alu" rgba="0.76 0.80 0.85 1.0" metallic="0.75" roughness="0.25"/>
    <material name="mat_alu_blue" rgba="0.18 0.48 0.88 1.0" metallic="0.65" roughness="0.25"/>
    <material name="mat_steel" rgba="0.58 0.61 0.65 1.0" metallic="0.85" roughness="0.2"/>
    <material name="mat_brass" rgba="0.88 0.68 0.24 1.0" metallic="0.80" roughness="0.25"/>
    <material name="mat_pom_gear" rgba="0.96 0.94 0.88 1.0" roughness="0.35"/>
    <material name="mat_rod_red" rgba="0.85 0.22 0.22 1.0" metallic="0.55" roughness="0.25"/>
    <material name="mat_ballast" rgba="0.20 0.22 0.25 1.0" metallic="0.85" roughness="0.35"/>
    <material name="mat_silicone" rgba="0.15 0.16 0.18 1.0" roughness="0.9"/>
    <material name="mat_servo_sts" rgba="0.12 0.28 0.56 1.0" metallic="0.4" roughness="0.35"/>
    <material name="mat_servo_scs" rgba="0.22 0.22 0.24 1.0" roughness="0.45"/>
    <material name="mat_battery" rgba="0.96 0.72 0.12 1.0" roughness="0.4"/>
    <material name="mat_pcb" rgba="0.10 0.58 0.28 1.0" roughness="0.4"/>
    <material name="mat_tpu_ear" rgba="0.95 0.55 0.72 0.95" roughness="0.5"/>
{assets_str}
  </asset>

  <worldbody>
    <light pos="0.35 -0.30 0.75" dir="-0.35 0.30 -0.8" diffuse="0.9 0.9 0.95" castshadow="true"/>
    <light pos="-0.35 0.35 0.65" dir="0.35 -0.35 -0.7" diffuse="0.45 0.5 0.6"/>
    <geom name="desk" type="plane" pos="0 0 0" size="1 1 0.05" material="desk_mat"/>
    <camera name="iso_cam" pos="0.34 -0.26 0.20" xyaxes="0.60 0.80 0 -0.22 0.16 0.96"/>

    <!-- Torso & Weighted Base (R2 total robot mass = 0.878 kg incl. 250g steel ballast) -->
    <body name="torso" pos="0 0 0">
      {free_xml}
      <inertial pos="0.000 0 0.032" mass="0.540" diaginertia="0.00072 0.00080 0.00095"/>
      <!-- Fast primitive collision footprint (104x116mm base) -->
      <geom name="col_base" type="cylinder" pos="0 0 0.005" size="0.052 0.005" rgba="0 0 0 0"/>
{geoms_for("torso", "      ")}

      <!-- Fixed 3-Mic sites -->
      <site name="mic_left" pos="0 0.042 0.072" size="0.0025" rgba="0.1 0.9 0.3 1"/>
      <site name="mic_right" pos="0 -0.042 0.072" size="0.0025" rgba="0.1 0.9 0.3 1"/>
      <site name="mic_front" pos="0.048 0 0.058" size="0.0025" rgba="0.1 0.9 0.3 1"/>

      <!-- Axis 1: Hollow Yaw Turntable (z=0.055m) -->
      <body name="yaw_platform" pos="0 0 0.055">
        <inertial pos="0.001 0 0.015" mass="0.090" diaginertia="0.00006 0.00006 0.00009"/>
        <joint name="neck_yaw" type="hinge" axis="0 0 1" limited="true" range="-0.7854 0.7854" damping="0.004"/>
{geoms_for("yaw_platform", "        ")}

        <!-- Central U-Joint (z_world = 0.118m) -->
        <body name="u_joint_pitch" pos="0 0 0.063">
          <inertial pos="0 0 0" mass="0.008" diaginertia="1e-6 1e-6 1e-6"/>
          <joint name="head_pitch" type="hinge" axis="0 -1 0" limited="true" range="-0.35 0.62" stiffness="0.020" damping="0.004" armature="0.00005"/>

          <body name="head" pos="0 0 0">
            <joint name="head_roll" type="hinge" axis="1 0 0" limited="true" range="-0.35 0.35" stiffness="0.020" damping="0.004" armature="0.00005"/>
            <inertial pos="0.008 0 0.036" mass="0.180" diaginertia="0.00062 0.00058 0.00072"/>
{geoms_for("head", "            ")}
            <site name="head_attach_left" pos="0.018 0.018 0" size="0.002" rgba="1 0.2 0.2 1"/>
            <site name="head_attach_right" pos="0.018 -0.018 0" size="0.002" rgba="1 0.2 0.2 1"/>
            <site name="push_top_point" pos="0.005 0 0.062" size="0.002" rgba="1 0 0 0"/>

            <!-- Axis 4 & 5: TPU 95A Hollowed Big Ears (4.95g spine + ~16g skin = ~0.021 kg each) -->
            <body name="ear_left" pos="0 0.056 0.036">
              <joint name="ear_left_joint" type="hinge" axis="1 0 0" limited="true" range="-0.40 0.96" damping="0.0015"/>
              <inertial pos="0 0.020 -0.032" mass="0.021" diaginertia="0.000022 0.000022 0.000008"/>
              <geom name="col_ear_l" type="capsule" fromto="0 0.005 0  0 0.045 -0.082" size="0.012" rgba="0 0 0 0"/>
{geoms_for("ear_left", "              ")}
            </body>

            <body name="ear_right" pos="0 -0.056 0.036">
              <joint name="ear_right_joint" type="hinge" axis="-1 0 0" limited="true" range="-0.40 0.96" damping="0.0015"/>
              <inertial pos="0 -0.020 -0.032" mass="0.021" diaginertia="0.000022 0.000022 0.000008"/>
              <geom name="col_ear_r" type="capsule" fromto="0 -0.005 0  0 -0.045 -0.082" size="0.012" rgba="0 0 0 0"/>
{geoms_for("ear_right", "              ")}
            </body>
          </body>
        </body>

        <!-- Axis 2: Left Horn & Pushrod -->
        <body name="horn_left" pos="-0.002 0.018 0.019">
          <inertial pos="0.010 0 0" mass="0.005" diaginertia="1e-6 1e-6 1e-6"/>
          <joint name="servo_left_joint" type="hinge" axis="0 -1 0" limited="true" range="-1.10 1.10" damping="0.002"/>
{geoms_for("horn_left", "          ")}
          <body name="rod_left" pos="0.020 0 0">
            <inertial pos="0 0 0.022" mass="0.004" diaginertia="1e-6 1e-6 1e-6"/>
            <joint name="rod_left_pitch" type="hinge" axis="0 1 0" damping="0.0001" armature="1e-6"/>
            <joint name="rod_left_roll" type="hinge" axis="1 0 0" damping="0.0001" armature="1e-6"/>
{geoms_for("rod_left", "            ")}
            <site name="rod_left_top" pos="0 0 0.044" size="0.0015" rgba="0.2 1 0.2 1"/>
          </body>
        </body>

        <!-- Axis 3: Right Horn & Pushrod -->
        <body name="horn_right" pos="-0.002 -0.018 0.019">
          <inertial pos="0.010 0 0" mass="0.005" diaginertia="1e-6 1e-6 1e-6"/>
          <joint name="servo_right_joint" type="hinge" axis="0 -1 0" limited="true" range="-1.10 1.10" damping="0.002"/>
{geoms_for("horn_right", "          ")}
          <body name="rod_right" pos="0.020 0 0">
            <inertial pos="0 0 0.022" mass="0.004" diaginertia="1e-6 1e-6 1e-6"/>
            <joint name="rod_right_pitch" type="hinge" axis="0 1 0" damping="0.0001" armature="1e-6"/>
            <joint name="rod_right_roll" type="hinge" axis="1 0 0" damping="0.0001" armature="1e-6"/>
{geoms_for("rod_right", "            ")}
            <site name="rod_right_top" pos="0 0 0.044" size="0.0015" rgba="0.2 1 0.2 1"/>
          </body>
        </body>
      </body>
    </body>
  </worldbody>

  <contact>
    <exclude body1="torso" body2="yaw_platform"/>
    <exclude body1="torso" body2="head"/>
    <exclude body1="head" body2="ear_left"/>
    <exclude body1="head" body2="ear_right"/>
  </contact>

  <equality>
    <connect name="loop_left" site1="rod_left_top" site2="head_attach_left"/>
    <connect name="loop_right" site1="rod_right_top" site2="head_attach_right"/>
  </equality>

  <actuator>
    <position name="act_neck_yaw" joint="neck_yaw" kp="1.8" kv="0.12" forcerange="-0.44 0.44" ctrlrange="-0.7854 0.7854"/>
    <position name="act_servo_left" joint="servo_left_joint" kp="2.4" kv="0.10" forcerange="-0.44 0.44" ctrlrange="-1.05 1.05"/>
    <position name="act_servo_right" joint="servo_right_joint" kp="2.4" kv="0.10" forcerange="-0.44 0.44" ctrlrange="-1.05 1.05"/>
    <position name="act_ear_left" joint="ear_left_joint" kp="0.45" kv="0.025" forcerange="-0.22 0.22" ctrlrange="-0.40 0.96"/>
    <position name="act_ear_right" joint="ear_right_joint" kp="0.45" kv="0.025" forcerange="-0.22 0.22" ctrlrange="-0.40 0.96"/>
  </actuator>
</mujoco>
"""


def main() -> None:
    models_dir = Path(__file__).resolve().parent / "models"
    (models_dir / "cinnamoroll_r2_mesh.xml").write_text(build_xml(free_base=True), encoding="utf-8")
    (models_dir / "cinnamoroll_r2_mesh_fixed.xml").write_text(build_xml(free_base=False), encoding="utf-8")
    print("R2_MESH_MJCF_OK:", models_dir / "cinnamoroll_r2_mesh.xml")


if __name__ == "__main__":
    main()
