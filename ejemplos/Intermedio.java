public class Intermedio {
    static int factorial(int n) {
        if (n <= 1) {
            return 1;
        }
        return n * factorial(n - 1);
    }

    static int sumaPares(int[] datos) {
        int suma = 0;
        for (int i = 0; i < datos.length; i++) {
            if (datos[i] % 2 == 0 && datos[i] > 0) {
                suma += datos[i];
            }
        }
        return suma;
    }

    static double promedio(int a, int b, int c) {
        return (a + b + c) / 3.0;
    }

    public static void main(String[] args) {
        int[] numeros = {4, 7, 10, 3};
        int x = 5;
        int y = x * 2 + 3 * (x - 1);
        while (x > 0 || y < 0) {
            x--;
        }
        boolean mayor = y > 10 && !(x == 0);
        String texto = mayor ? "mayor" : "menor";
        switch (y) {
            case 1:
                System.out.println("uno");
                break;
            case 2:
            case 3:
                System.out.println("dos o tres");
                break;
            default:
                System.out.println("otro");
        }
        do {
            x++;
        } while (x < 3);
        System.out.println(factorial(5) + sumaPares(numeros) + promedio(1, 2, 3) + texto);
    }
}
