public class Figuras {
    public static void main(String[] args) {
        Figura[] figuras = new Figura[3];
        figuras[0] = new Rectangulo(2, 3);
        figuras[1] = new Rectangulo(5);
        figuras[2] = new Circulo(1.5);
        for (Figura f : figuras) {
            System.out.println(f.describir());
        }
        System.out.println(figuras[0] + " " + Figura.creadas);
        Contador c = new Contador();
        for (int i = 0; i < 4; i++) c.incrementa();
        System.out.println(c.estado() + " " + c.getValor());
        Nodo lista = null;
        for (int i = 1; i <= 4; i++) lista = new Nodo(i * i, lista);
        int suma = 0;
        for (Nodo n = lista; n != null; n = n.siguiente) suma += n.dato;
        System.out.println("suma " + suma);
        Figura o = figuras[2];
        if (o instanceof Circulo) {
            Circulo circ = (Circulo) o;
            System.out.println("radio " + circ.radio);
        }
        System.out.println(o instanceof Rectangulo);
        System.out.println(figuras[1].area());
    }
}

abstract class Figura {
    static int creadas = 0;
    protected String nombre;

    Figura(String nombre) {
        this.nombre = nombre;
        creadas++;
    }

    abstract double area();

    String describir() {
        return nombre + " de area " + area();
    }

    public String toString() {
        return "Figura(" + nombre + ")";
    }
}

class Rectangulo extends Figura {
    double ancho, alto;

    Rectangulo(double ancho, double alto) {
        super("rectangulo");
        this.ancho = ancho;
        this.alto = alto;
    }

    Rectangulo(double lado) {
        this(lado, lado);
        nombre = "cuadrado";
    }

    double area() {
        return ancho * alto;
    }
}

class Circulo extends Figura {
    double radio;

    Circulo(double radio) {
        super("circulo");
        this.radio = radio;
    }

    double area() {
        return 3 * radio * radio;
    }

    String describir() {
        return "Un circulo: " + super.describir();
    }
}

class Nodo {
    int dato;
    Nodo siguiente;

    Nodo(int dato, Nodo siguiente) {
        this.dato = dato;
        this.siguiente = siguiente;
    }
}

class Contador {
    private int valor = 10;
    private int[] historial = new int[3];

    void incrementa() {
        historial[valor % 3] = valor;
        valor++;
    }

    int getValor() {
        return valor;
    }

    String estado() {
        return "c=" + valor + " " + historial[0] + historial[1] + historial[2];
    }
}
