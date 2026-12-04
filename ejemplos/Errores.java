public class Errores {
    int campo;

    int suma(int a, int b) {
        int r = a + b;
    }

    void vacio() {
        return 5;
    }

    static void estatico() {
        campo = 3;
        imprimir();
    }

    void imprimir() {
        String s = "hola;
        char c = 'ab';
        char d = '';
        int 9x = 4;
        int n = 12abc;
        double precio = 3.5 # 2;
        String t = "esc\q";
        int grande = 99999999999;
    }

    void tipos() {
        int x = "texto";
        String nombre = 'a';
        float f = 3.14;
        byte b = 300;
        boolean flag = 1;
        int y;
        System.out.println(y);
        final int k = 1;
        k = 2;
        int x = 3;
        if (x = 5) { }
        while (x) { }
        break;
        String a = "a", bb = "b";
        if (a == bb) { }
        int[] arr = new int[3];
        arr.length();
        String str = "abc";
        int l = str.length;
        int div = 10 / 0;
        Object o = new Object();
        o.metodoQueNoExiste();
        suma(1);
        suma("a", 2);
        int z = (int) "5";
        ArrayList<int> lista;
    }

    int conRetorno(int v) {
        if (v > 0) {
            return 1;
        }
    }

    int inalcanzable() {
        return 1;
        int w = 2;
    }
}
