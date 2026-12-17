"""Parametric generator for Cinnamoroll (玉桂狗) 5-DoF Explicit Closed-Loop MuJoCo MJCF.

Single Source of Truth linked to ADR-001 & phase2_neck_feasibility.py V1 geometry:
- Total seated height: ~200 mm
- Neck: Lower independent Yaw joint (±45 deg) + Central U-joint (passive Pitch/Roll)
  driven EXCLUSIVELY by 2 actuated servo horns + 2 physical pushrods closed via
  MuJoCo <connect> equality constraints (8 joints - 6 constraints = 2 exact DoF).
- Ears: 2 independent head-mounted lightweight floppy ears (left/right flap & perk).
- Sensors: Right-eye monocular virtual camera (+15 deg neutral face tilt), 3 fixed torso
  microphone sites, head-top & back touch sites.
- Variants:
  1) cinnamoroll_5dof.xml           (fixed base, nominal 0.24 kg head+ears)
  2) cinnamoroll_5dof_worst.xml     (fixed base, worst-case 0.30 kg + plush spring)
  3) cinnamoroll_5dof_freebase.xml  (free-standing on desk plane for push/tip-over tests)
"""

from __future__ import annotations

from pathlib import Path


def generate_mjcf(
    *,
    free_base: bool = False,
    head_core_mass: float = 0.190,
    ear_mass: float = 0.025,
    plush_stiffness: float = 0.020,
    plush_damping: float = 0.004,
    desk_friction: float = 0.60,
) -> str:
    # V1 verified neck geometry (meters)
    a = 0.018
    b = 0.018
    r_horn = 0.020
    h_servo = 0.044
    rod_len = 0.044

    # World vertical layout (desk at z=0)
    z_yaw = 0.078
    z_u_local = 0.040          # U-joint center at z_world = 0.118 m
    z_servo_local = z_u_local - h_servo  # -0.004 m -> z_world = 0.074 m
    x_servo = a - r_horn       # -0.002 m

    free_joint_xml = '<freejoint name="base_free"/>' if free_base else ""

    return f"""<mujoco model="cinnamoroll_5dof">
  <compiler angle="radian" coordinate="local" inertiafromgeom="false"/>
  <option timestep="0.002" gravity="0 0 -9.81" integrator="implicitfast" solver="Newton" iterations="80" tolerance="1e-10"/>

  <default>
    <equality solref="0.002 1" solimp="0.99 0.999 0.0005 0.5 2"/>
    <geom contype="1" conaffinity="1" condim="3" friction="{desk_friction:.2f} 0.005 0.0001"/>
    <joint armature="0.00015" damping="0.002"/>
  </default>

  <asset>
    <texture name="grid" type="2d" builtin="checker" width="512" height="512" rgb1="0.92 0.94 0.97" rgb2="0.84 0.88 0.93"/>
    <material name="desk_mat" texture="grid" texrepeat="6 6" reflectance="0.05"/>
    <material name="plush_white" rgba="0.97 0.97 0.99 1"/>
    <material name="blush_pink" rgba="0.98 0.72 0.78 1"/>
    <material name="eye_blue" rgba="0.12 0.34 0.72 1"/>
    <material name="mech_alu" rgba="0.55 0.62 0.70 1"/>
    <material name="mech_accent" rgba="0.22 0.52 0.85 1"/>
    <material name="rod_steel" rgba="0.28 0.30 0.34 1"/>
  </asset>

  <worldbody>
    <light pos="0.3 0.2 0.8" dir="-0.3 -0.2 -1" diffuse="0.9 0.9 0.95"/>
    <geom name="desk" type="plane" pos="0 0 0" size="1 1 0.05" material="desk_mat" contype="1" conaffinity="1"/>
    <camera name="observer_cam" pos="0.42 -0.26 0.24" xyaxes="0.52 0.85 0 -0.18 0.11 0.98"/>

    <!-- Seated Cinnamoroll Torso & Weighted Base (z=0..0.105 m) -->
    <body name="torso" pos="0 0 0">
      {free_joint_xml}
      <!-- Weighted lower torso + battery + MCU + fixed 3-mic array (0.42 kg, low CG at z=36mm) -->
      <inertial pos="0.002 0 0.036" mass="0.420" diaginertia="0.00055 0.00062 0.00072"/>

      <!-- Flat elliptical footprint contact pad (116mm wide x 104mm deep -> front margin ~52mm) -->
      <geom name="base_pad" type="cylinder" pos="0 0 0.005" size="0.052 0.005" material="mech_alu" contype="1" conaffinity="1"/>
      <geom name="torso_plush" type="ellipsoid" pos="0 0 0.052" size="0.052 0.058 0.048" material="plush_white" contype="2" conaffinity="0"/>
      <!-- Cute stubby seated paws & cinnamon-roll tail (visual/clearance geometry) -->
      <geom name="paw_left" type="ellipsoid" pos="0.038 0.036 0.018" size="0.020 0.016 0.015" material="plush_white" contype="1" conaffinity="1"/>
      <geom name="paw_right" type="ellipsoid" pos="0.038 -0.036 0.018" size="0.020 0.016 0.015" material="plush_white" contype="1" conaffinity="1"/>
      <geom name="tail_roll" type="cylinder" pos="-0.055 0 0.030" euler="1.5708 0 0" size="0.016 0.014" material="plush_white" contype="0" conaffinity="0"/>

      <!-- Fixed-frame 3-Microphone Array (non-collinear triangle on torso) -->
      <site name="mic_left" pos="0.000 0.042 0.072" size="0.003" rgba="0.1 0.8 0.3 1"/>
      <site name="mic_right" pos="0.000 -0.042 0.072" size="0.003" rgba="0.1 0.8 0.3 1"/>
      <site name="mic_front" pos="0.048 0.000 0.058" size="0.003" rgba="0.1 0.8 0.3 1"/>
      <site name="touch_back" pos="-0.050 0.000 0.062" size="0.008" rgba="0.9 0.6 0.1 0.6"/>

      <!-- Axis 1: Independent Neck Yaw Turntable (bearing carries overturning moment) -->
      <body name="yaw_platform" pos="0 0 {z_yaw:.4f}">
        <inertial pos="0.002 0 0.002" mass="0.060" diaginertia="0.00004 0.00004 0.00006"/>
        <joint name="neck_yaw" type="hinge" axis="0 0 1" limited="true" range="-0.7854 0.7854" damping="0.004"/>
        <geom name="yaw_disc" type="cylinder" pos="0 0 0" size="0.030 0.005" material="mech_alu" contype="0" conaffinity="0"/>
        <geom name="center_post" type="cylinder" pos="0 0 0.020" size="0.006 0.020" material="mech_alu" contype="0" conaffinity="0"/>

        <!-- Central U-Joint (Passive Pitch + Roll; NO direct head actuator!) -->
        <body name="u_joint_pitch" pos="0 0 {z_u_local:.4f}">
          <inertial pos="0 0 0" mass="0.008" diaginertia="1e-6 1e-6 1e-6"/>
          <!-- +q = look UP (rotation by -q about +y -> axis = 0 -1 0) -->
          <joint name="head_pitch" type="hinge" axis="0 -1 0" limited="true" range="-0.35 0.62"
                 stiffness="{plush_stiffness:.4f}" damping="{plush_damping:.4f}" armature="0.00005"/>
          <geom name="ujoint_core" type="sphere" size="0.006" material="mech_accent" contype="0" conaffinity="0"/>

          <!-- Cinnamoroll Head (Child of U-Joint Roll) -->
          <body name="head" pos="0 0 0">
            <!-- +q = tilt right (left ear up, right ear down) -->
            <joint name="head_roll" type="hinge" axis="1 0 0" limited="true" range="-0.35 0.35"
                   stiffness="{plush_stiffness:.4f}" damping="{plush_damping:.4f}" armature="0.00005"/>
            <inertial pos="0.012 0 0.036" mass="{head_core_mass:.4f}" diaginertia="0.00065 0.00060 0.00075"/>

            <!-- Cinnamoroll Wide Rounded Head Plush (~118mm W x 82mm H x 86mm D -> top ~200mm) -->
            <geom name="head_plush" type="ellipsoid" pos="0.006 0 0.040" size="0.043 0.059 0.041" material="plush_white" contype="2" conaffinity="0"/>
            <!-- Subtle face orientation cue: eyes, blush, snout (+15 deg neutral upward tilt) -->
            <geom name="eye_left" type="ellipsoid" pos="0.044 0.024 0.037" size="0.005 0.006 0.008" material="eye_blue" contype="0" conaffinity="0"/>
            <geom name="eye_right" type="ellipsoid" pos="0.044 -0.024 0.037" size="0.005 0.006 0.008" material="eye_blue" contype="0" conaffinity="0"/>
            <geom name="blush_left" type="ellipsoid" pos="0.040 0.034 0.028" size="0.004 0.009 0.005" material="blush_pink" contype="0" conaffinity="0"/>
            <geom name="blush_right" type="ellipsoid" pos="0.040 -0.034 0.028" size="0.004 0.009 0.005" material="blush_pink" contype="0" conaffinity="0"/>

            <!-- Sites for closed-loop pushrod connections -->
            <site name="head_attach_left" pos="{a:.4f} {b:.4f} 0.0000" size="0.003" rgba="1 0.2 0.2 1"/>
            <site name="head_attach_right" pos="{a:.4f} {-b:.4f} 0.0000" size="0.003" rgba="1 0.2 0.2 1"/>

            <!-- Face gaze frame (+15 deg upward bias = -0.2618 rad around +y) & right-eye camera -->
            <site name="face_gaze" pos="0.048 0 0.037" euler="0 -0.2618 0" size="0.004" rgba="0.1 0.8 1 1"/>
            <site name="touch_head_top" pos="0.005 0 0.081" size="0.010" rgba="0.9 0.6 0.1 0.6"/>
            <site name="push_top_point" pos="0.005 0 0.062" size="0.004" rgba="1 0 0 1"/>
            <camera name="eye_cam" pos="0.048 -0.024 0.037" euler="0 -0.2618 0" fovy="78"/>

            <!-- Axis 4: Left Big Floppy Ear (mounted at left side of head) -->
            <body name="ear_left" pos="0.002 0.056 0.036">
              <!-- +q lifts left ear outward/upward -->
              <joint name="ear_left_joint" type="hinge" axis="1 0 0" limited="true" range="-0.40 0.96" damping="0.0015"/>
              <inertial pos="0 0.022 -0.036" mass="{ear_mass:.4f}" diaginertia="0.00003 0.00003 0.00001"/>
              <geom name="ear_left_geom" type="capsule" fromto="0 0.006 0  -0.004 0.030 -0.082" size="0.017" material="plush_white" contype="1" conaffinity="1"/>
              <site name="ear_left_tip" pos="-0.004 0.032 -0.098" size="0.004" rgba="1 0.4 0.7 1"/>
            </body>

            <!-- Axis 5: Right Big Floppy Ear (mounted at right side of head) -->
            <body name="ear_right" pos="0.002 -0.056 0.036">
              <!-- +q lifts right ear outward/upward (mirror axis = -1 0 0) -->
              <joint name="ear_right_joint" type="hinge" axis="-1 0 0" limited="true" range="-0.40 0.96" damping="0.0015"/>
              <inertial pos="0 -0.022 -0.036" mass="{ear_mass:.4f}" diaginertia="0.00003 0.00003 0.00001"/>
              <geom name="ear_right_geom" type="capsule" fromto="0 -0.006 0  -0.004 -0.030 -0.082" size="0.017" material="plush_white" contype="1" conaffinity="1"/>
              <site name="ear_right_tip" pos="-0.004 -0.032 -0.098" size="0.004" rgba="1 0.4 0.7 1"/>
            </body>
          </body>
        </body>

        <!-- Axis 2: Left Tilt Servo Horn + Physical Pushrod (closed via equality connect) -->
        <body name="horn_left" pos="{x_servo:.4f} {b:.4f} {z_servo_local:.4f}">
          <inertial pos="{r_horn*0.5:.4f} 0 0" mass="0.005" diaginertia="1e-6 1e-6 1e-6"/>
          <joint name="servo_left_joint" type="hinge" axis="0 -1 0" limited="true" range="-1.10 1.10" damping="0.002"/>
          <geom name="horn_left_geom" type="capsule" fromto="0 0 0  {r_horn:.4f} 0 0" size="0.003" material="mech_accent" contype="0" conaffinity="0"/>
          <body name="rod_left" pos="{r_horn:.4f} 0 0">
            <inertial pos="0 0 {rod_len*0.5:.4f}" mass="0.004" diaginertia="1e-6 1e-6 1e-6"/>
            <joint name="rod_left_pitch" type="hinge" axis="0 1 0" damping="0.0001" armature="1e-6"/>
            <joint name="rod_left_roll" type="hinge" axis="1 0 0" damping="0.0001" armature="1e-6"/>
            <geom name="rod_left_geom" type="capsule" fromto="0 0 0  0 0 {rod_len:.4f}" size="0.0018" material="rod_steel" contype="0" conaffinity="0"/>
            <site name="rod_left_top" pos="0 0 {rod_len:.4f}" size="0.0025" rgba="0.2 1 0.2 1"/>
          </body>
        </body>

        <!-- Axis 3: Right Tilt Servo Horn + Physical Pushrod (closed via equality connect) -->
        <body name="horn_right" pos="{x_servo:.4f} {-b:.4f} {z_servo_local:.4f}">
          <inertial pos="{r_horn*0.5:.4f} 0 0" mass="0.005" diaginertia="1e-6 1e-6 1e-6"/>
          <joint name="servo_right_joint" type="hinge" axis="0 -1 0" limited="true" range="-1.10 1.10" damping="0.002"/>
          <geom name="horn_right_geom" type="capsule" fromto="0 0 0  {r_horn:.4f} 0 0" size="0.003" material="mech_accent" contype="0" conaffinity="0"/>
          <body name="rod_right" pos="{r_horn:.4f} 0 0">
            <inertial pos="0 0 {rod_len*0.5:.4f}" mass="0.004" diaginertia="1e-6 1e-6 1e-6"/>
            <joint name="rod_right_pitch" type="hinge" axis="0 1 0" damping="0.0001" armature="1e-6"/>
            <joint name="rod_right_roll" type="hinge" axis="1 0 0" damping="0.0001" armature="1e-6"/>
            <geom name="rod_right_geom" type="capsule" fromto="0 0 0  0 0 {rod_len:.4f}" size="0.0018" material="rod_steel" contype="0" conaffinity="0"/>
            <site name="rod_right_top" pos="0 0 {rod_len:.4f}" size="0.0025" rgba="0.2 1 0.2 1"/>
          </body>
        </body>
      </body>
    </body>
  </worldbody>

  <contact>
    <!-- Allow ears to collide with desk & paws, ignore internal self-collisions of linkage -->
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
    <!-- 5 REAL ACTUATORS ONLY (STS3032-class neck servos, SCS0009-class ear servos) -->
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
    models_dir.mkdir(parents=True, exist_ok=True)

    (models_dir / "cinnamoroll_5dof.xml").write_text(
        generate_mjcf(free_base=False, head_core_mass=0.190, ear_mass=0.025),
        encoding="utf-8",
    )
    (models_dir / "cinnamoroll_5dof_worst.xml").write_text(
        generate_mjcf(free_base=False, head_core_mass=0.240, ear_mass=0.030, plush_stiffness=0.035),
        encoding="utf-8",
    )
    (models_dir / "cinnamoroll_5dof_freebase.xml").write_text(
        generate_mjcf(free_base=True, head_core_mass=0.190, ear_mass=0.025, desk_friction=0.60),
        encoding="utf-8",
    )
    print("GENERATED_MJCF_MODELS_OK:", models_dir)


if __name__ == "__main__":
    main()
