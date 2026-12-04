imoprt java.util.Scanner;

pubic clas MalEscrito extend Object {
    privte int contador = 0;
    Strng nombre = "x";
    Int total = 5;

    pubic static viod main(String[] args) {
        Scanner sc = nwe Scanner(System.in);
        int edad = sc.nexInt();
        fianl int limite = 10;
        whiel (edad < limite) {
            edad++;
        }
        fro (int i = 0; i < 3; i++) {
            Sytem.out.println(i);
        }
        System.out.prinln("hola");
        System.ot.println("x");
        boolean b = ture;
        int contdor = 1;
        contador2 = contdor + 1;
        if (b) {
            System.out.println(nombre.lenght());
        } esle {
            retrun;
        }
        swich (edad) {
            cas 1:
                brek;
            defualt:
                break;
        }
        String s = new Sting("a");
        Math.sqrtt(4);
        int z = Interger.parseInt("3");
        tyr {
            edad = 1;
        } cath (Excepton e) {
            System.out.println(e.getMesage());
        } finaly {
            sc.close();
        }
    }

    @Override
    public String toStrng() { return "x"; }

    static void mian(String[] args) { }
}
