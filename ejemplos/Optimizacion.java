public class Optimizacion {
    static int cuadrado(int n) {
        return n * n;
    }

    public static void main(String[] args) {
        int base = 4;
        int altura = base * 2 + 1;
        int[] v = new int[10];
        int suma = 0;
        for (int i = 0; i < v.length; i++) {
            v[i] = i * 8;
            suma = suma + v[i] * 1 + 0;
        }
        if (base > 10) {
            System.out.println("nunca se imprime");
        }
        double radio = 2.5;
        double area = 3.14159 * radio * radio;
        System.out.println("altura: " + altura + ", suma: " + suma);
        System.out.println("area: " + area + ", cuadrado: " + cuadrado(altura));
    }
}
