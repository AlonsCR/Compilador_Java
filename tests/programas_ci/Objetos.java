import java.util.ArrayList;
import java.util.List;

abstract class Figura {
    static int creadas = 0;
    protected String nombre;
    protected int lados = 0;

    Figura(String nombre) {
        this.nombre = nombre;
        creadas++;
    }

    abstract double area();

    String describir() {
        return nombre + " con " + lados + " lados y area " + area();
    }

    @Override
    public String toString() {
        return "Figura(" + nombre + ")";
    }
}

class Rectangulo extends Figura {
    private double ancho, alto;

    Rectangulo(double ancho, double alto) {
        super("rectangulo");
        this.ancho = ancho;
        this.alto = alto;
        lados = 4;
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

    @Override
    String describir() {
        return "Un circulo: " + super.describir();
    }
}

class Contador {
    private int valor = 10;
    private int[] historial = new int[3];
    private static final String PREFIJO;

    static {
        PREFIJO = "c=";
    }

    void incrementa() {
        historial[valor % 3] = valor;
        valor++;
    }

    int getValor() {
        return valor;
    }

    String estado() {
        return PREFIJO + valor + " " + historial[0] + historial[1] + historial[2];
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

public class Objetos {
    public static void main(String[] args) {
        List<Figura> figuras = new ArrayList<>();
        figuras.add(new Rectangulo(2, 3));
        figuras.add(new Rectangulo(5));
        figuras.add(new Circulo(1.5));
        for (Figura f : figuras) {
            System.out.println(f.describir());
        }
        System.out.println(figuras.get(0) + " " + Figura.creadas + " " + figuras.size());
        Contador c = new Contador();
        for (int i = 0; i < 4; i++) c.incrementa();
        System.out.println(c.estado() + " " + c.getValor());
        Nodo lista = null;
        for (int i = 1; i <= 4; i++) lista = new Nodo(i * i, lista);
        int suma = 0;
        for (Nodo n = lista; n != null; n = n.siguiente) suma += n.dato;
        System.out.println("suma " + suma);
        Object o = figuras.get(2);
        if (o instanceof Circulo circ && circ.radio > 1) {
            System.out.println("radio " + circ.radio);
        }
        System.out.println(o instanceof Rectangulo);
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 3; i++) sb.append(i).append('-');
        System.out.println(sb.toString());
    }
}
