public class Arreglos {
    static void ordenar(int[] v) {
        for (int i = 0; i < v.length - 1; i++) {
            for (int j = 0; j < v.length - 1 - i; j++) {
                if (v[j] > v[j + 1]) {
                    int t = v[j];
                    v[j] = v[j + 1];
                    v[j + 1] = t;
                }
            }
        }
    }

    static int buscar(int[] v, int x) {
        int lo = 0, hi = v.length - 1;
        while (lo <= hi) {
            int mid = (lo + hi) / 2;
            if (v[mid] == x) return mid;
            if (v[mid] < x) lo = mid + 1;
            else hi = mid - 1;
        }
        return -1;
    }

    public static void main(String[] args) {
        int[] v = {9, 4, 7, 1, 8, 2, 6};
        ordenar(v);
        for (int i = 0; i < v.length; i++) System.out.print(v[i] + " ");
        System.out.println();
        System.out.println("indice de 7: " + buscar(v, 7) + ", de 5: " + buscar(v, 5));
        int[][] m = new int[3][4];
        for (int i = 0; i < 3; i++)
            for (int j = 0; j < 4; j++)
                m[i][j] = i * 4 + j;
        int traza = 0;
        for (int[] fila : m) {
            for (int x : fila) traza += x;
        }
        System.out.println("suma matriz " + traza + " filas " + m.length + " columnas " + m[0].length);
        double[] d = new double[3];
        d[0] = 1.5;
        d[2] = d[0] * 2;
        System.out.println(d[0] + " " + d[1] + " " + d[2]);
        String[] nombres = {"ana", "luis", "eva"};
        String todos = "";
        for (String n : nombres) todos += n + ";";
        System.out.println(todos);
        boolean[] marcas = new boolean[2];
        marcas[1] = true;
        System.out.println(marcas[0] + " " + marcas[1]);
        char[] letras = {'h', 'o', 'l', 'a'};
        String palabra = "";
        for (char ch : letras) palabra = palabra + ch;
        System.out.println(palabra);
        int[] cuenta = new int[5];
        cuenta[2]++;
        cuenta[2] += 10;
        System.out.println(cuenta[2]);
        System.out.println(v[7]);
    }
}
