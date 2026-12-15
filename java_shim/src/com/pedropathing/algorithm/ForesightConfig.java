package com.pedropathing.algorithm;

import com.pedropathing.controllers.Controller;
import com.pedropathing.math.Matrix;
import com.pedropathing.math.Vector2D;

import java.util.function.Consumer;

/**
 * Pedro Pathing 3.x {@code ForesightConfig}。
 * 保留真实 API 属性名与默认值，供 {@code Constants} 与 {@code PedroPathDriver} 直接配置。
 */
public class ForesightConfig {

    public static final class Property<T> {
        private T value;

        public Property(T initial) {
            this.value = initial;
        }

        public void set(T value) {
            this.value = value;
        }

        public T get() {
            return value;
        }
    }

    public final Property<Controller> forwardTranslational = new Property<>(Controller.proportional(0.35));
    public final Property<Controller> strafeTranslational = new Property<>(Controller.proportional(0.45));
    public final Property<Controller> headingFeedback = new Property<>(Controller.proportional(1.8));
    public final Property<Controller> coast = new Property<>(Controller.proportionalFeedforward(0.01));
    public final Property<Controller> brake = new Property<>(Controller.proportionalFeedforward(0.01));

    public final Property<Vector2D> headingBrakeCoefficients = new Property<>(Vector2D.cartesian(0.07, 0.005));
    public final Property<Matrix> linearBrakeCoefficients = new Property<>(Matrix.diag(0.12, 0.09));
    public final Property<Matrix> quadraticBrakeCoefficients = new Property<>(Matrix.diag(0.001, 0.001));

    public final Property<Double> maxAchievableForwardVelocity = new Property<>(80.0);
    public final Property<Double> maxAchievableStrafeVelocity = new Property<>(65.0);
    public final Property<Double> naturalForwardDeceleration = new Property<>(28.0);
    public final Property<Double> naturalStrafeDeceleration = new Property<>(60.0);
    public final Property<Double> maxVelocityConstraint = new Property<>(80.0);
    public final Property<Double> maxAccelerationConstraint = new Property<>(Double.POSITIVE_INFINITY);

    public ForesightConfig() {}

    public ForesightConfig(Consumer<ForesightConfig> configure) {
        if (configure != null) {
            configure.accept(this);
        }
    }
}
