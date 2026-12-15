package com.qualcomm.hardware.lynx;

/** FTC SDK 12 {@code LynxModule} 模拟桩（支持 BulkCachingMode 配置）。 */
public class LynxModule {

    public enum BulkCachingMode {
        OFF,
        AUTO,
        MANUAL
    }

    private BulkCachingMode mode = BulkCachingMode.OFF;

    public void setBulkCachingMode(BulkCachingMode mode) {
        this.mode = mode != null ? mode : BulkCachingMode.OFF;
    }

    public BulkCachingMode getBulkCachingMode() {
        return mode;
    }

    public void clearBulkCache() {}
}
