import time
import rclpy
from rclpy.node import Node
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from geometry_msgs.msg import Twist
from delivery_mission_interfaces.action import DeliveryMission

class DeliveryMissionServer(Node):
    def __init__(self):
        super().__init__('delivery_mission_server')
        # Publisher
        self.velocity_publisher = self.create_publisher(
            Twist,
            '/cmd_vel',
            10
        )
        # Action server
        self.mission_action_server = ActionServer(
            self,
            DeliveryMission,
            '/delivery_mission',
            execute_callback=self.execute_mission_callback,
            goal_callback=self.goal_callback,
            cancel_callback=self.cancel_callback
        )
        # Mission state
        self.mission_active = False
        self.get_logger().info('Delivery Mission Server Started')

    def goal_callback(self, goal_request):
        """Accept or reject an incoming goal before execution starts."""
        if self.mission_active:
            self.get_logger().warn('REJECTED: a mission is already running')
            return GoalResponse.REJECT
        if goal_request.timeout <= 0.0:
            self.get_logger().warn('REJECTED: timeout must be greater than 0')
            return GoalResponse.REJECT
        self.get_logger().info(
            f'GOAL ACCEPTED: speed={goal_request.speed:.2f} '
            f'pickup_duration={goal_request.pickup_duration:.2f}s '
            f'delivery_duration={goal_request.delivery_duration:.2f}s '
            f'timeout={goal_request.timeout:.2f}s'
        )
        return GoalResponse.ACCEPT

    def cancel_callback(self, goal_handle):
        """Allow the client to cancel a running mission."""
        self.get_logger().warn('CANCEL REQUEST received')
        return CancelResponse.ACCEPT

    def execute_mission_callback(self, goal_handle):
        """Run the 3-phase delivery mission."""

        speed             = goal_handle.request.speed
        pickup_duration   = goal_handle.request.pickup_duration      # FIX: updated field name
        delivery_duration = goal_handle.request.delivery_duration    # FIX: now comes from goal
        timeout           = goal_handle.request.timeout
        # Pickup simulation duration (stop and wait)
        pickup_wait = 3.0

        self.mission_active = True
        feedback_msg = DeliveryMission.Feedback()
        result       = DeliveryMission.Result()

        start_time     = time.time()
        sleep_duration = 0.25  # 4 Hz feedback loop
        # ── Helper: check timeout & cancel ──────────────────────────────
        def should_abort():
            elapsed = time.time() - start_time
            if goal_handle.is_cancel_requested:
                self._publish_stop()
                goal_handle.canceled()
                result.success = False
                result.message = 'Mission canceled by client'
                self.mission_active = False
                self.get_logger().warn('MISSION CANCELED')
                return True, result
            if elapsed >= timeout:
                self._publish_stop()
                goal_handle.abort()
                result.success = False
                result.message = 'Mission timeout'
                self.mission_active = False
                self.get_logger().error('MISSION TIMEOUT')
                return True, result
            return False, None
        # ── Phase 1: Drive to pickup location ───────────────────────────
        self.get_logger().info('PHASE 1: Driving to pickup location')
        phase_start = time.time()

        while time.time() - phase_start < pickup_duration:
            aborted, res = should_abort()
            if aborted:
                return res

            elapsed  = time.time() - start_time
            remaining = max(0.0, timeout - elapsed)

            self._publish_velocity(speed)

            feedback_msg.remaining_time  = remaining
            feedback_msg.pickup_progress = 0.0
            goal_handle.publish_feedback(feedback_msg)
            self.get_logger().info(f'PHASE 1 | remaining={remaining:.2f}s')
            time.sleep(sleep_duration)
        # ── Phase 2: Stop and simulate pickup ───────────────────────────
        self.get_logger().info('PHASE 2: Picking up package')
        self._publish_stop()
        pickup_start = time.time()

        while time.time() - pickup_start < pickup_wait:
            aborted, res = should_abort()
            if aborted:
                return res

            elapsed   = time.time() - start_time
            remaining = max(0.0, timeout - elapsed)
            progress  = min(1.0, (time.time() - pickup_start) / pickup_wait)

            feedback_msg.remaining_time  = remaining
            feedback_msg.pickup_progress = progress
            goal_handle.publish_feedback(feedback_msg)
            self.get_logger().info(
                f'PHASE 2 | pickup_progress={progress:.2f} remaining={remaining:.2f}s'
            )
            time.sleep(sleep_duration)
        # ── Phase 3: Drive to delivery location ─────────────────────────
        self.get_logger().info('PHASE 3: Driving to delivery location')
        phase_start = time.time()

        while time.time() - phase_start < delivery_duration:
            aborted, res = should_abort()
            if aborted:
                return res

            elapsed   = time.time() - start_time
            remaining = max(0.0, timeout - elapsed)

            self._publish_velocity(speed)

            feedback_msg.remaining_time  = remaining
            feedback_msg.pickup_progress = 1.0
            goal_handle.publish_feedback(feedback_msg)
            self.get_logger().info(f'PHASE 3 | remaining={remaining:.2f}s')
            time.sleep(sleep_duration)
        # ── Mission complete ─────────────────────────────────────────────
        self._publish_stop()
        goal_handle.succeed()
        result.success = True
        result.message = f'Delivery completed successfully in {time.time() - start_time:.2f}s'
        self.mission_active = False
        self.get_logger().info('MISSION COMPLETED SUCCESSFULLY')
        return result

    def _publish_velocity(self, speed: float):
        cmd = Twist()
        cmd.linear.x  = speed
        cmd.angular.z = 0.0
        self.velocity_publisher.publish(cmd)

    def _publish_stop(self):
        cmd = Twist()
        cmd.linear.x  = 0.0
        cmd.angular.z = 0.0
        self.velocity_publisher.publish(cmd)


def main(args=None):
    rclpy.init(args=args)
    server = DeliveryMissionServer()

    try:
        rclpy.spin(server)
    except KeyboardInterrupt:
        pass
    finally:
        server.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()