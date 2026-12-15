package com.pedropathing.drivetrain;

/** 机体系底盘驱动功率（forward +前, strafe +左, turn 依底盘约定）。 */
public class DrivePowers {

    private final double forward;
    private final double strafe;
    private final double turn;

    public DrivePowers(double forward, double strafe, double turn) {
        this.forward = forward;
        this.strafe = strafe;
        this.turn = turn;
    }

    public double forward() { return forward; }
    public double strafe() { return strafe; }
    public double turn() { return turn; }
}
