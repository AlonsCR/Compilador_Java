public class Arreglos {
    static int fib(int n) {
        return n < 2 ? n : fib(n - 1) + fib(n - 2);
    }

    static void burbuja(int[] v) {
        for (int i = 0; i < v.length - 1; i++) {
            for (int j = 0; j < v.length - 1 - i; j++) {
                if (v[j] > v[j + 1]) {
                    int tmp = v[j];
                    v[j] = v[j + 1];
                    v[j + 1] = tmp;
                }
            }
        }
    }

    static int[][] multiplica(int[][] a, int[][] b) {
        int n = a.length;
        int[][] c = new int[n][n];
        for (int i = 0; i < n; i++)
            for (int j = 0; j < n; j++) {
                int s = 0;
                for (int k = 0; k < n; k++) s += a[i][k] * b[k][j];
                c[i][j] = s;
            }
        return c;
    }

    static double promedio(int... datos) {
        double suma = 0;
        for (int d : datos) suma += d;
        return suma / datos.length;
    }

    public static void main(String[] args) {
        for (int i = 0; i <= 10; i++) System.out.print(fib(i) + " ");
        System.out.println();
        int[] v = {9, 4, 7, 1, 8, 2};
        burbuja(v);
        for (int x : v) System.out.print(x + ",");
        System.out.println();
        int[][] a = {{1, 2}, {3, 4}};
        int[][] b = {{5, 6}, {7, 8}};
        int[][] c = multiplica(a, b);
        for (int[] fila : c) {
            for (int x : fila) System.out.print(x + " ");
            System.out.println();
        }
        System.out.println(promedio(new int[]{1, 2, 3, 4}));
        char[] letras = new char[3];
        letras[0] = 'a';
        letras[1] = (char) (letras[0] + 1);
        letras[2] = 'c';
        letras[2]++;
        String s = "";
        for (char ch : letras) s += ch;
        System.out.println(s + " " + letras.length);
        long grande = 1;
        for (int i = 0; i < 20; i++) grande *= 3;
        System.out.println(grande);
        double d = 1;
        int entero = 7;
        d = d + entero / 2;
        float f = entero;
        System.out.println(d + " " + f + " " + (entero / 2.0) + " " + (double) entero / 2);
        int maximo = Integer.MIN_VALUE;
        for (int x : v) maximo = Math.max(maximo, x);
        System.out.println(maximo + " " + Math.sqrt(16) + " " + Math.abs(-3));
    }
}
