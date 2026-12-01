public class Tipos {
    static double mitad(double v) {
        return v / 2;
    }

    static long cuadrado(long v) {
        return v * v;
    }

    static int codigo(char c) {
        return c;
    }

    public static void main(String[] args) {
        char letra = 'a' + 1;
        int ascii = 'z';
        char desdeInt = 72;
        System.out.println(letra + " " + ascii + " " + desdeInt + " " + (char) (ascii - 25));
        byte b = 10;
        b += 120;
        short s = 1000;
        s *= 40;
        System.out.println(b + " " + s);
        int grandote = 2147483647;
        grandote++;
        long largo = 2147483647;
        largo++;
        System.out.println(grandote + " " + largo + " " + cuadrado(100000));
        double d = -7.9;
        int truncado = (int) d;
        long redondeo = (long) (d * 10);
        System.out.println(truncado + " " + redondeo + " " + mitad(7) + " " + codigo('A'));
        float f = 1.5f;
        f += 1;
        double mezcla = 5 / 2 + 5 / 2.0 + f;
        System.out.println(f + " " + mezcla);
        int n = 3;
        double r = n > 2 ? 1 : 2.5;
        System.out.println(r);
        Integer caja = 40;
        int suma = caja + 2;
        Double real = 2.5;
        double total = real * caja;
        System.out.println(suma + " " + total);
        char c = 'x';
        switch (c) {
            case 'a':
                System.out.println("a");
                break;
            case 'x':
                System.out.println("equis");
                break;
        }
        c++;
        c += 1;
        System.out.println(c);
        String texto = "";
        for (char k = 'a'; k <= 'e'; k++) texto += k;
        System.out.println(texto + texto.length() + texto.charAt(2));
        int h = 0x1F + 0b101 + 017 + 1_000;
        System.out.println(h + " " + (h << 3) + " " + (-h >> 1));
        System.out.println(10 == 10.0);
        System.out.println(1 + 2 + "3" + 4 + 5);
    }
}
