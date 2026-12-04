public class Numeros {
    static int factorial(int n) {
        if (n <= 1) return 1;
        return n * factorial(n - 1);
    }

    static int fibonacci(int n) {
        int a = 0, b = 1;
        for (int i = 0; i < n; i++) {
            int t = a + b;
            a = b;
            b = t;
        }
        return a;
    }

    static boolean esPrimo(int n) {
        if (n < 2) return false;
        for (int d = 2; d * d <= n; d++) {
            if (n % d == 0) return false;
        }
        return true;
    }

    static int mcd(int a, int b) {
        while (b != 0) {
            int r = a % b;
            a = b;
            b = r;
        }
        return a;
    }

    public static void main(String[] args) {
        System.out.println("factorial(10) = " + factorial(10));
        System.out.println("fibonacci(30) = " + fibonacci(30));
        int primos = 0;
        for (int i = 0; i < 100; i++) {
            if (esPrimo(i)) primos++;
        }
        System.out.println("primos < 100: " + primos);
        System.out.println("mcd(84, 36) = " + mcd(84, 36));
        int x = 7;
        int y = x * 2 + 3 * (x - 1);
        System.out.println(y + " " + (y / 4) + " " + (y % 4) + " " + (-y / 4) + " " + (-y % 4));
        System.out.println((x << 3) + " " + (-64 >> 2) + " " + (-64 >>> 28) + " " + (x & 3) + " " + (x | 8) + " " + (x ^ 5) + " " + (~x));
        int grande = 2147483647;
        System.out.println(grande + 1);
        System.out.println(Integer.MAX_VALUE + " " + Integer.MIN_VALUE);
        char c = 'A';
        c += 2;
        System.out.println(c);
        System.out.println((int) c);
        System.out.println((char) (c + 1));
        boolean b = x > 3 && !(y == 0);
        System.out.println(b);
        System.out.println(Math.max(3, 9) + " " + Math.min(-2, 5) + " " + Math.abs(-17));
        int suma = 0;
        int k = 0;
        do {
            suma += k;
            k += 3;
        } while (k < 20);
        System.out.println("suma " + suma);
        switch (x) {
            case 1:
                System.out.println("uno");
                break;
            case 7:
                System.out.println("siete");
            case 8:
                System.out.println("ocho");
                break;
            default:
                System.out.println("otro");
        }
        String t = x > 5 ? "grande" : "chico";
        System.out.println(t);
    }
}
