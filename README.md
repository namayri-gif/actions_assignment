# Assignment 3: TurtleBot3 Delivery Mission Action

## Overview
This project implements a ROS 2 Actions-based mission system for TurtleBot3 using Python. The robot executes a 3-phase delivery mission: it drives to a pickup location, stops to simulate picking up a package, then drives to a delivery location before stopping and reporting the mission result.

The project is divided into two ROS 2 packages:
- `delivery_mission_interfaces` — Contains the custom action definition
- `delivery_mission_controller` — Contains the delivery mission action server logic

---

## Project Structure
```
package_delivery_ws/
├── delivery_mission_interfaces/
│   ├── action/
│   │   └── DeliveryMission.action
│   ├── CMakeLists.txt
│   └── package.xml
│
├── delivery_mission_controller/
│   ├── delivery_mission_controller/
│   │   ├── __init__.py
│   │   └── delivery_mission_node.py
│   ├── resource/
│   │   └── delivery_mission_controller
│   ├── package.xml
│   ├── setup.cfg
│   └── setup.py
│
└── README.md
```

---

## Action Definition
**File:** `delivery_mission_interfaces/action/DeliveryMission.action`

```
float32 speed
float32 pickup_duration
float32 delivery_duration
float32 timeout
---
bool success
string message
---
float32 remaining_time
float32 pickup_progress
```

### Field Meanings

| Section | Field | Description |
|---------|-------|-------------|
| Goal | `speed` | Forward speed of the robot in m/s |
| Goal | `pickup_duration` | How long to drive to the pickup location (seconds) |
| Goal | `delivery_duration` | How long to drive to the delivery location (seconds) |
| Goal | `timeout` | Maximum allowed mission time before abort (seconds) |
| Result | `success` | Whether the mission completed successfully |
| Result | `message` | Final status description |
| Feedback | `remaining_time` | Time remaining before timeout |
| Feedback | `pickup_progress` | Pickup simulation progress (0.0 → 1.0) |

---

## System Behavior

**Phase 1: Drive to Pickup Location**
- Publishes velocity commands to `/cmd_vel`
- Drives forward at the given `speed` for `pickup_duration` seconds
- Streams feedback with `remaining_time` and `pickup_progress = 0.0`

**Phase 2: Simulate Pickup**
- Stops the robot completely
- Waits 3 seconds to simulate picking up a package
- Streams `pickup_progress` from `0.0` to `1.0` during the wait

**Phase 3: Drive to Delivery Location**
- Drives forward at the same `speed` for `delivery_duration` seconds
- Streams feedback with `remaining_time` and `pickup_progress = 1.0`
- Stops the robot and reports mission success

**Timeout Handling**
- A timer starts when the goal is accepted
- If `elapsed_time >= timeout` at any phase: robot stops immediately, action is aborted, returns `success = false`, `message = "Mission timeout"`

**Cancel Handling**
- The client can cancel the mission at any time
- Robot stops immediately on cancel
- Returns `success = false`, `message = "Mission canceled by client"`

**Goal Rejection**
- A second goal is rejected if a mission is already running
- A goal with `timeout <= 0` is rejected before execution starts

### State Overview

| Phase | Trigger | Action |
|-------|---------|--------|
| Phase 1 | Goal accepted | Drive forward for `pickup_duration` seconds |
| Phase 2 | Phase 1 complete | Stop and simulate pickup for 3 seconds |
| Phase 3 | Phase 2 complete | Drive forward for `delivery_duration` seconds |
| Aborted | Timeout reached | Stop immediately, return failure |
| Canceled | Client request | Stop immediately, return canceled |

---

## Topics Used

| Topic | Type | Role |
|-------|------|------|
| `/cmd_vel` | `geometry_msgs/msg/Twist` | Publishes velocity commands to drive the robot |

## Action Server

| Action | Type | Role |
|--------|------|------|
| `/delivery_mission` | `delivery_mission_interfaces/action/DeliveryMission` | Accepts and executes delivery mission goals |

---

## Build

Clone the repository into your workspace and build both packages:

```bash
cd ~/workspaces/package_delivery_ws
colcon build
source install/setup.bash
```

---

## Running the Code

**Step 1 — Launch Gazebo simulation**
```bash
export TURTLEBOT3_MODEL=burger
ros2 launch turtlebot3_gazebo turtlebot3_world.launch.py
```

**Step 2 — Run the Action Server**
```bash
ros2 run delivery_mission_controller delivery_mission_server
```

Expected output:
```
[INFO] [delivery_mission_server]: Delivery Mission Server Started
```

**Step 3 — Send a Goal**
```bash
ros2 action send_goal /delivery_mission delivery_mission_interfaces/action/DeliveryMission \
"{speed: 0.2, pickup_duration: 5.0, delivery_duration: 5.0, timeout: 30.0}" --feedback
```

Expected feedback during execution:
```
Feedback:
  remaining_time: 24.5
  pickup_progress: 0.0
```

Expected result on completion:
```
Result:
  success: true
  message: Delivery completed successfully in 13.05s
```

---

## Notes
- Set `timeout` high enough to cover all three phases combined, otherwise the mission will abort mid-execution
- `pickup_duration` and `delivery_duration` control drive time, not distance — speed and environment affect how far the robot actually travels
- No dedicated client node is needed. ROS 2 ships a built-in CLI tool that can send action goals directly from the terminal

---

## Verification
The system was tested using TurtleBot3 in Gazebo simulation. The following was verified:
- Robot drives forward for the correct pickup duration
- Robot stops and simulates pickup with progress feedback (0.0 → 1.0)
- Robot drives forward again for the correct delivery duration
- Timeout correctly aborts the mission and stops the robot
- Cancel request stops the robot immediately and returns the correct result
- Final result message is received by the client

<img width="1184" height="362" alt="image" src="https://github.com/user-attachments/assets/f8e44ad0-9ab4-4a99-b95f-6e92f54cedda" />
<img width="958" height="330" alt="image" src="https://github.com/user-attachments/assets/89fbfdbd-7560-402c-a42b-b1fc521708ca" />
<img width="992" height="360" alt="image" src="https://github.com/user-attachments/assets/d6dc3138-75ac-484b-863b-81633a4b007f" />

<img width="665" height="710" alt="image" src="https://github.com/user-attachments/assets/ecd3825c-0b30-4b99-b2d9-3434aaeba101" />

