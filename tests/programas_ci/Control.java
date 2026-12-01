public class Control {
    static int llamadas = 0;

    static boolean verdad(String s) {
        System.out.println("verdad " + s);
        llamadas++;
        return true;
    }

    static boolean falso(String s) {
        System.out.println("falso " + s);
        llamadas++;
        return false;
    }

    public static void main(String[] args) {
        if (falso("a") && verdad("b")) System.out.println("no");
        if (verdad("c") || falso("d")) System.out.println("si");
        if (!(falso("e") || falso("f")) && verdad("g")) System.out.println("ok1");
        boolean b = verdad("h") && (falso("i") || verdad("j"));
        System.out.println(b + " " + llamadas);

        int x = 3;
        int y = x++ + ++x;
        System.out.println(x + " " + y);
        int[] a = new int[5];
        int i = 0;
        a[i++] = 10;
        a[i++] = 20;
        a[i] += 5;
        a[0] *= 3;
        System.out.println(a[0] + " " + a[1] + " " + a[2] + " " + i);
        int z = i-- - --i;
        System.out.println(z + " " + i);

        externo:
        for (int p = 0; p < 4; p++) {
            for (int q = 0; q < 4; q++) {
                if (q == 2) continue externo;
                if (p == 3) break externo;
                System.out.print(p + "" + q + " ");
            }
        }
        System.out.println();

        int n = 0;
        do {
            n += 2;
            if (n == 6) continue;
            System.out.print(n + " ");
        } while (n < 10);
        System.out.println();

        for (int k = 0; k < 7; k++) {
            switch (k % 4) {
                case 0:
                    System.out.print("cero ");
                case 1:
                    System.out.print("uno ");
                    break;
                case 2:
                    System.out.print("dos ");
                    break;
                default:
                    System.out.print("otro ");
            }
        }
        System.out.println();

        String dia = "mar";
        switch (dia) {
            case "lun" -> System.out.println("lunes");
            case "mar" -> System.out.println("martes");
            default -> System.out.println("otro");
        }

        int m = 17;
        String t = m > 10 ? (m > 15 ? "grande" : "medio") : "chico";
        System.out.println(t);
        int cuenta = 0;
        while (true) {
            cuenta++;
            if (cuenta > 4) break;
        }
        System.out.println(cuenta);
        int bits = (5 & 3) | (8 ^ 2) << 1;
        System.out.println(bits + " " + (-17 >> 2) + " " + (-17 >>> 28) + " " + ~5);
        System.out.println(-7 / 2 + " " + -7 % 2 + " " + 7 / -2 + " " + 7.5 % 2);
    }
}
