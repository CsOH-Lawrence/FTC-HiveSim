package com.pedropathing.math;

/** 轻量矩阵实现（供 SwappedPinpointLocalizer 里程计积分与 ForesightConfig 使用）。 */
public class Matrix {

    private final double[][] data;

    public Matrix(double[][] data) {
        int r = data.length;
        int c = r > 0 ? data[0].length : 0;
        this.data = new double[r][c];
        for (int i = 0; i < r; i++) {
            System.arraycopy(data[i], 0, this.data[i], 0, c);
        }
    }

    public static Matrix diag(double... values) {
        int n = values.length;
        double[][] m = new double[n][n];
        for (int i = 0; i < n; i++) {
            m[i][i] = values[i];
        }
        return new Matrix(m);
    }

    public static Matrix rotationTransform(double rad) {
        double c = Math.cos(rad);
        double s = Math.sin(rad);
        return new Matrix(new double[][]{
            {c, -s, 0.0},
            {s,  c, 0.0},
            {0.0, 0.0, 1.0}
        });
    }

    public int rows() { return data.length; }
    public int cols() { return data.length > 0 ? data[0].length : 0; }
    public double get(int r, int c) { return data[r][c]; }

    public Matrix times(Matrix other) {
        int r = this.rows();
        int k = this.cols();
        int c = other.cols();
        double[][] out = new double[r][c];
        for (int i = 0; i < r; i++) {
            for (int j = 0; j < c; j++) {
                double sum = 0.0;
                for (int p = 0; p < k; p++) {
                    sum += this.data[i][p] * other.data[p][j];
                }
                out[i][j] = sum;
            }
        }
        return new Matrix(out);
    }
}
