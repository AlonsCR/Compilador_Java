import java.util.Scanner;
public class Mixto {
    static double tasa = 0.05;
    static final int LIMITE = 3;

    static int suma(int a, int b) { return a + b; }
    static double suma(double a, double b) { return a + b + 0.5; }
    static long pot(long b, int e) { long r = 1; for (int i = 0; i < e; i++) r *= b; return r; }
    static double interes(double c, int anios) {
        if (anios == 0) return c;
        return interes(c * (1 + tasa), anios - 1);
    }

    public static void main(String[] args) {
        Animal[] zoo = { new Perro("Firulais"), new Gato(), new Perro("Rex") };
        for (Animal a : zoo) System.out.println(a.sonido());
        System.out.println(zoo[1] + " " + Perro.perros);
        System.out.println(suma(2, 3) + " " + suma(2.0, 3.0));
        System.out.println(pot(3, 30) + " " + pot(-2, 63) + " " + (pot(2, 40) / 1000) + " " + (pot(2, 40) % 1000));
        System.out.println(interes(1000, 3));
        Cuenta c = new Cuenta(100);
        for (int i = 0; i < LIMITE; i++) c.depositar(10.25);
        System.out.println(c.getSaldo() + " " + c.getMovimientos());
        String s1 = "abc";
        String s2 = "abc";
        System.out.println(s1 == s2);
        System.out.println(s1.equals(s2));
        long l = Long.MAX_VALUE;
        System.out.println(l + " " + (l + 1) + " " + (l >> 60) + " " + (-l >>> 60));
        float f = 0.1f;
        System.out.println(f + " " + (f * 3) + " " + (double) f);
        int[] v = new int[4];
        int k = 0;
        while (true) {
            if (k >= v.length) break;
            v[k] = k * k;
            k++;
        }
        System.out.println(v[3] + v[2]);
        Scanner sc = new Scanner(System.in);
        System.out.print("Numero: ");
        int n = sc.nextInt();
        double d = sc.nextDouble();
        String w = sc.next();
        sc.nextLine();
        String linea = sc.nextLine();
        System.out.println();
        System.out.println(n * 2 + " " + d / 2 + " " + w.toUpperCase() + " [" + linea + "]");
        sc.close();
        Perro p = (Perro) zoo[2];
        System.out.println(p.getNombre().length() + p.getNombre());
        System.out.println(10 / (k - 4));
    }
}


interface Animal {
    String sonido();
    default String presentarse() { return "Soy un animal"; }
}

class Perro implements Animal {
    private String nombre;
    static int perros = 0;
    Perro(String n) { nombre = n; perros++; }
    public String sonido() { return nombre + " dice guau"; }
    String getNombre() { return nombre; }
}

class Gato implements Animal {
    public String sonido() { return "miau"; }
    public String toString() { return "Gato!"; }
}

class Cuenta {
    private double saldo;
    private long movimientos;
    Cuenta(double inicial) { saldo = inicial; }
    void depositar(double m) { saldo += m; movimientos++; registrar(); }
    private void registrar() { if (movimientos % 2 == 0) System.out.println("par"); }
    double getSaldo() { return saldo; }
    long getMovimientos() { return movimientos; }
}

