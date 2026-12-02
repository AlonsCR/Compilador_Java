public class Cadenas {
    static String repetir(String s, int n) {
        String r = "";
        for (int i = 0; i < n; i++) r += s;
        return r;
    }

    static boolean palindromo(String s) {
        int i = 0, j = s.length() - 1;
        while (i < j) {
            if (s.charAt(i) != s.charAt(j)) return false;
            i++;
            j--;
        }
        return true;
    }

    public static void main(String[] args) {
        String s = "Hola";
        String t = s + " mundo";
        System.out.println(t + " (" + t.length() + ")");
        System.out.println(repetir("ab", 3));
        System.out.println(palindromo("reconocer") + " " + palindromo("java"));
        System.out.println(t.substring(5) + "|" + t.substring(0, 4) + "|" + t.indexOf("mun") + "|" + t.indexOf("x"));
        System.out.println(t.toUpperCase() + " " + "ABC".toLowerCase());
        System.out.println(s.equals("Hola") + " " + s.equals("hola") + " " + "abc".compareTo("abd") + " " + t.contains("mundo"));
        System.out.println("" + 1 + 2 + " " + (1 + 2) + " " + 'x' + true + null);
        String vacia = "";
        System.out.println(vacia.isEmpty() + " " + s.isEmpty());
        int n = Integer.parseInt("1234") + 1;
        System.out.println(n);
        System.out.println(String.valueOf(3.5) + String.valueOf(7));
        String dia = "mar";
        switch (dia) {
            case "lun" -> System.out.println("lunes");
            case "mar" -> System.out.println("martes");
            default -> System.out.println("otro");
        }
        System.out.println("acentos: canción ñandú");
        System.out.println("tab\tfin \"comillas\" \\");
        char c = t.charAt(1);
        System.out.println(c);
    }
}
