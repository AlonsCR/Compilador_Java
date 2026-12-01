class SaldoInsuficiente extends Exception {
    int faltante;

    SaldoInsuficiente(String msg, int faltante) {
        super(msg);
        this.faltante = faltante;
    }
}

public class Excepciones {
    static int saldo = 100;

    static void retirar(int monto) throws SaldoInsuficiente {
        if (monto > saldo) {
            throw new SaldoInsuficiente("no alcanza", monto - saldo);
        }
        saldo -= monto;
    }

    static int conFinally(int x) {
        try {
            if (x > 0) return x * 2;
            System.out.println("x no positivo");
        } finally {
            System.out.println("finally " + x);
        }
        return -1;
    }

    static int divide(int a, int b) {
        try {
            return a / b;
        } catch (ArithmeticException e) {
            System.out.println("error: " + e.getMessage());
            return 0;
        }
    }

    static String anidado(int[] v, int i) {
        String r = "";
        try {
            try {
                r += "a";
                r += v[i];
                r += "b";
            } catch (IllegalStateException e) {
                r += "nunca";
            } finally {
                r += "F1";
            }
            r += "c";
        } catch (RuntimeException e) {
            r += "R";
        }
        return r;
    }

    static int ciclo() {
        int total = 0;
        for (int i = 0; i < 5; i++) {
            try {
                if (i == 1) continue;
                if (i == 3) break;
                total += i;
            } finally {
                total += 100;
            }
        }
        return total;
    }

    public static void main(String[] args) {
        try {
            retirar(30);
            retirar(50);
            retirar(40);
            System.out.println("no llega");
        } catch (SaldoInsuficiente e) {
            System.out.println(e.getMessage() + " faltan " + e.faltante + " saldo " + saldo);
        }
        System.out.println(conFinally(5));
        System.out.println(conFinally(-1));
        System.out.println(divide(10, 3) + " " + divide(1, 0));
        int[] v = {7};
        System.out.println(anidado(v, 0) + " " + anidado(v, 3));
        System.out.println(ciclo());
        try {
            throw new IllegalArgumentException("malo");
        } catch (IllegalStateException | IllegalArgumentException e) {
            System.out.println("multi " + e.getMessage());
        }
    }
}
