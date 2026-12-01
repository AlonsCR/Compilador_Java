package escuela;

import java.util.ArrayList;
import java.util.List;
import java.util.HashMap;
import java.util.Map;
import java.util.Scanner;

interface Figura {
    double area();
    default String nombre() { return "figura"; }
}

abstract class Animal implements Comparable<Animal> {
    protected String nombre;
    private static int contador = 0;

    public Animal(String nombre) {
        this.nombre = nombre;
        contador++;
    }

    public abstract String sonido();

    public static int getContador() { return contador; }

    @Override
    public int compareTo(Animal otro) {
        return nombre.compareTo(otro.nombre);
    }

    @Override
    public String toString() {
        return nombre + " dice " + sonido();
    }
}

class Perro extends Animal {
    public Perro(String nombre) { super(nombre); }

    @Override
    public String sonido() { return "guau"; }
}

class Circulo implements Figura {
    private final double radio;
    Circulo(double radio) { this.radio = radio; }
    public double area() { return Math.PI * radio * radio; }
}

enum Color { ROJO, VERDE, AZUL }

class MiError extends Exception {
    public MiError(String msg) { super(msg); }
}

public class Correcto {
    static final int MAX = 10;

    static int factorial(int n) {
        if (n <= 1) {
            return 1;
        }
        return n * factorial(n - 1);
    }

    static double promedio(int[] datos) throws MiError {
        if (datos.length == 0) {
            throw new MiError("arreglo vacío");
        }
        int suma = 0;
        for (int d : datos) {
            suma += d;
        }
        return (double) suma / datos.length;
    }

    static String clasificar(int nota) {
        switch (nota / 10) {
            case 10:
            case 9:
                return "A";
            case 8:
                return "B";
            default:
                return "C";
        }
    }

    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        List<Animal> animales = new ArrayList<>();
        animales.add(new Perro("Firulais"));
        Map<String, Integer> edades = new HashMap<>();
        edades.put("Ana", 20);
        int edad = edades.get("Ana");
        long grande = 100L;
        float f = 2.5f;
        char letra = 'a' + 1;
        byte b = 10;
        int[][] matriz = new int[3][3];
        int[] numeros = {1, 2, 3, 4};
        String texto = "Hola";
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < numeros.length; i++) {
            matriz[i % 3][0] = numeros[i];
            sb.append(numeros[i]).append(',');
        }
        for (Animal a : animales) {
            System.out.println(a);
        }
        Color c = Color.ROJO;
        switch (c) {
            case ROJO -> System.out.println("rojo");
            case VERDE -> System.out.println("verde");
            default -> System.out.println("otro");
        }
        Figura fig = new Circulo(2.0);
        System.out.printf("%.2f%n", fig.area());
        try {
            System.out.println(promedio(numeros));
        } catch (MiError e) {
            System.out.println("Error: " + e.getMessage());
        } finally {
            sc.close();
        }
        int x = 5;
        while (x > 0) {
            x--;
        }
        boolean par = x % 2 == 0 && texto.length() > 2 || !texto.isEmpty();
        String res = par ? "par" : "impar";
        Runnable r = () -> System.out.println("lambda");
        r.run();
        Runnable anon = new Runnable() {
            @Override
            public void run() {
                System.out.println(texto.toUpperCase());
            }
        };
        anon.run();
        System.out.println(factorial(MAX) + " " + clasificar(95) + res + grande + f + letra + b + edad
                + sb.toString() + Animal.getContador() + Math.max(3, 4) + Integer.parseInt("42"));
        if (texto.equals("Hola")) System.out.println(texto.charAt(0));
        else System.out.println(texto.substring(1));
        do {
            x++;
        } while (x < 3);
        Object o = texto;
        if (o instanceof String s2) {
            System.out.println(s2.length());
        }
    }
}
