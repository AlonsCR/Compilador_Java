public class Reales {
    static double promedio(int[] datos) {
        int suma = 0;
        for (int d : datos) suma += d;
        return (double) suma / datos.length;
    }

    static double raiz(double x) {
        double r = x;
        for (int i = 0; i < 20; i++) r = (r + x / r) / 2;
        return r;
    }

    public static void main(String[] args) {
        double a = 2.5;
        double b = 4;
        System.out.println(a + b);
        System.out.println(a * b);
        System.out.println(a / b);
        System.out.println(b / 3);
        System.out.println(0.1 + 0.2);
        System.out.println(-a);
        System.out.println(10 % 3.5);
        System.out.println(promedio(new int[]{3, 4, 5, 6}));
        System.out.println(raiz(2));
        System.out.println(Math.sqrt(144) + " " + Math.pow(2, 10) + " " + Math.floor(-2.5) + " " + Math.ceil(2.1));
        System.out.println(Math.abs(-3.75) + " " + Math.max(1.5, 2.5) + " " + Math.round(2.5) + " " + Math.round(-2.5));
        int entero = (int) 9.99;
        System.out.println(entero);
        System.out.println((int) -9.99);
        System.out.println(1e10 + " " + 1.5e-5 + " " + 123456789.0 + " " + 1234567.0);
        System.out.println(100.0 / 3);
        double area = Math.PI * 2 * 2;
        System.out.println("area " + area);
        boolean mayor = a < b;
        System.out.println(mayor + " " + (a >= b) + " " + (a == 2.5));
        double acum = 0;
        for (int i = 1; i <= 10; i++) acum += 1.0 / i;
        System.out.println(acum);
    }
}
