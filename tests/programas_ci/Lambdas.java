interface Operacion {
    int aplicar(int a, int b);
}

interface Saludo {
    String saluda(String n);
}

public class Lambdas {
    private int base = 1000;

    static int opera(Operacion op, int a, int b) {
        return op.aplicar(a, b);
    }

    int conBase(int x) {
        Operacion op = (a, b) -> a + b + base;
        return op.aplicar(x, 1);
    }

    public static void main(String[] args) {
        int factor = 3;
        Operacion suma = (a, b) -> a + b;
        Operacion escala = (a, b) -> {
            int r = a * factor;
            return r + b;
        };
        System.out.println(opera(suma, 2, 5) + " " + opera(escala, 4, 1));
        String prefijo = "Hola, ";
        Saludo s = new Saludo() {
            public String saluda(String n) {
                return prefijo + n + "!";
            }
        };
        System.out.println(s.saluda("Ana"));
        Runnable r = () -> System.out.println("corriendo " + factor);
        r.run();
        System.out.println(new Lambdas().conBase(5));
        class Local {
            int doble(int v) {
                return v * 2 * factor;
            }
        }
        Local l = new Local();
        System.out.println(l.doble(7));
    }
}
