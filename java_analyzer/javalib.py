JAVA_LANG = frozenset({
    'Object', 'String', 'System', 'Math', 'Integer', 'Double', 'Float', 'Long', 'Short', 'Byte',
    'Boolean', 'Character', 'Number', 'StringBuilder', 'StringBuffer', 'Thread', 'Runnable',
    'Comparable', 'Iterable', 'CharSequence', 'Throwable', 'Exception', 'RuntimeException', 'Error',
    'IllegalArgumentException', 'IllegalStateException', 'ArithmeticException',
    'NullPointerException', 'ArrayIndexOutOfBoundsException', 'IndexOutOfBoundsException',
    'StringIndexOutOfBoundsException', 'NumberFormatException', 'ClassCastException',
    'UnsupportedOperationException', 'InterruptedException', 'CloneNotSupportedException',
    'NegativeArraySizeException', 'StackOverflowError', 'OutOfMemoryError', 'AutoCloseable',
    'Override', 'Deprecated', 'SuppressWarnings', 'FunctionalInterface', 'Enum', 'Void', 'Class',
    'Cloneable', 'Record',
})

PACKAGES = {
    'java.util': frozenset({
        'Scanner', 'ArrayList', 'List', 'LinkedList', 'HashMap', 'Map', 'TreeMap', 'LinkedHashMap',
        'HashSet', 'Set', 'TreeSet', 'LinkedHashSet', 'Arrays', 'Collections', 'Random', 'Iterator',
        'Queue', 'Deque', 'ArrayDeque', 'Stack', 'PriorityQueue', 'Optional', 'Objects', 'Collection',
        'Comparator', 'Vector', 'StringJoiner', 'InputMismatchException', 'NoSuchElementException',
        'ConcurrentModificationException', 'Date', 'Locale', 'UUID', 'StringTokenizer',
    }),
    'java.io': frozenset({
        'IOException', 'FileNotFoundException', 'File', 'FileReader', 'FileWriter', 'BufferedReader',
        'BufferedWriter', 'InputStreamReader', 'PrintWriter', 'PrintStream', 'InputStream',
        'OutputStream', 'Serializable', 'UncheckedIOException', 'Closeable', 'EOFException',
        'FileInputStream', 'FileOutputStream', 'ObjectInputStream', 'ObjectOutputStream',
    }),
    'java.util.function': frozenset({
        'Function', 'Consumer', 'Supplier', 'Predicate', 'BiFunction', 'BinaryOperator',
        'UnaryOperator', 'BiConsumer', 'BiPredicate', 'IntFunction', 'IntPredicate',
    }),
    'java.util.stream': frozenset({'Stream', 'Collectors', 'IntStream', 'DoubleStream', 'LongStream'}),
    'java.time': frozenset({'LocalDate', 'LocalDateTime', 'LocalTime', 'Duration', 'Period', 'Instant'}),
    'java.math': frozenset({'BigInteger', 'BigDecimal', 'RoundingMode'}),
    'java.text': frozenset({'DecimalFormat', 'SimpleDateFormat', 'NumberFormat'}),
    'java.nio.file': frozenset({'Files', 'Path', 'Paths'}),
}

PKG_OF = {cls: pkg for pkg, classes in PACKAGES.items() for cls in classes}
KNOWN_TYPES = JAVA_LANG | frozenset(PKG_OF)
FULL_NAMES = frozenset({f'java.lang.{c}' for c in JAVA_LANG} | {f'{p}.{c}' for c, p in PKG_OF.items()})

INTERFACES = frozenset({
    'List', 'Map', 'Set', 'Collection', 'Iterable', 'Queue', 'Deque', 'Runnable', 'Comparable',
    'Comparator', 'CharSequence', 'Iterator', 'Function', 'Consumer', 'Supplier', 'Predicate',
    'BiFunction', 'BinaryOperator', 'UnaryOperator', 'BiConsumer', 'BiPredicate', 'Serializable',
    'AutoCloseable', 'Closeable', 'Stream', 'Cloneable', 'IntFunction', 'IntPredicate', 'Path',
})

PARENT = {
    'Number': 'Object', 'Integer': 'Number', 'Double': 'Number', 'Float': 'Number', 'Long': 'Number',
    'Short': 'Number', 'Byte': 'Number', 'BigInteger': 'Number', 'BigDecimal': 'Number',
    'Throwable': 'Object', 'Exception': 'Throwable', 'Error': 'Throwable',
    'RuntimeException': 'Exception', 'IOException': 'Exception', 'InterruptedException': 'Exception',
    'CloneNotSupportedException': 'Exception', 'FileNotFoundException': 'IOException',
    'EOFException': 'IOException', 'UncheckedIOException': 'RuntimeException',
    'IllegalArgumentException': 'RuntimeException', 'NumberFormatException': 'IllegalArgumentException',
    'IllegalStateException': 'RuntimeException', 'ArithmeticException': 'RuntimeException',
    'NullPointerException': 'RuntimeException', 'IndexOutOfBoundsException': 'RuntimeException',
    'ArrayIndexOutOfBoundsException': 'IndexOutOfBoundsException',
    'StringIndexOutOfBoundsException': 'IndexOutOfBoundsException',
    'ClassCastException': 'RuntimeException', 'UnsupportedOperationException': 'RuntimeException',
    'NegativeArraySizeException': 'RuntimeException', 'NoSuchElementException': 'RuntimeException',
    'InputMismatchException': 'NoSuchElementException',
    'ConcurrentModificationException': 'RuntimeException',
    'StackOverflowError': 'Error', 'OutOfMemoryError': 'Error',
    'LinkedHashMap': 'HashMap', 'LinkedHashSet': 'HashSet', 'Stack': 'Vector',
    'PrintStream': 'OutputStream', 'FileOutputStream': 'OutputStream', 'FileInputStream': 'InputStream',
}

IFACES = {
    'ArrayList': ('List',), 'LinkedList': ('List', 'Deque'), 'Vector': ('List',),
    'List': ('Collection',), 'Set': ('Collection',), 'Queue': ('Collection',), 'Deque': ('Queue',),
    'Collection': ('Iterable',), 'HashSet': ('Set',), 'TreeSet': ('Set',), 'HashMap': ('Map',),
    'TreeMap': ('Map',), 'ArrayDeque': ('Deque',), 'PriorityQueue': ('Queue',),
    'String': ('CharSequence', 'Comparable'), 'StringBuilder': ('CharSequence',),
    'StringBuffer': ('CharSequence',), 'Integer': ('Comparable',), 'Double': ('Comparable',),
    'Long': ('Comparable',), 'Character': ('Comparable',), 'Boolean': ('Comparable',),
    'Thread': ('Runnable',), 'Scanner': ('Iterator', 'Closeable'), 'Closeable': ('AutoCloseable',),
    'BufferedReader': ('Closeable',), 'FileReader': ('Closeable',), 'FileWriter': ('Closeable',),
    'PrintWriter': ('Closeable',), 'BufferedWriter': ('Closeable',),
}

FIELDS = {
    'System': {'out': 'PrintStream', 'err': 'PrintStream', 'in': 'InputStream'},
    'Math': {'PI': 'double', 'E': 'double'},
    'Integer': {'MAX_VALUE': 'int', 'MIN_VALUE': 'int', 'SIZE': 'int', 'BYTES': 'int'},
    'Long': {'MAX_VALUE': 'long', 'MIN_VALUE': 'long'},
    'Short': {'MAX_VALUE': 'short', 'MIN_VALUE': 'short'},
    'Byte': {'MAX_VALUE': 'byte', 'MIN_VALUE': 'byte'},
    'Character': {'MAX_VALUE': 'char', 'MIN_VALUE': 'char'},
    'Double': {'MAX_VALUE': 'double', 'MIN_VALUE': 'double', 'POSITIVE_INFINITY': 'double',
               'NEGATIVE_INFINITY': 'double', 'NaN': 'double'},
    'Float': {'MAX_VALUE': 'float', 'MIN_VALUE': 'float', 'POSITIVE_INFINITY': 'float',
              'NEGATIVE_INFINITY': 'float', 'NaN': 'float'},
    'Boolean': {'TRUE': 'Boolean', 'FALSE': 'Boolean'},
}

# nombre retorno aridad ; '*' = estático ; aridad N, N-M o N+ ; E/K/V = genéricos, NUM = tipo numérico de los argumentos
_SPECS = {
    'Object': "equals boolean 1; hashCode int 0; toString String 0; getClass Class 0; notify void 0; "
              "notifyAll void 0; wait void 0-2",
    'String': "length int 0; charAt char 1; substring String 1-2; indexOf int 1-2; lastIndexOf int 1-2; "
              "equals boolean 1; equalsIgnoreCase boolean 1; compareTo int 1; compareToIgnoreCase int 1; "
              "toUpperCase String 0-1; toLowerCase String 0-1; trim String 0; strip String 0; "
              "stripLeading String 0; stripTrailing String 0; isEmpty boolean 0; isBlank boolean 0; "
              "contains boolean 1; startsWith boolean 1-2; endsWith boolean 1; replace String 2; "
              "replaceAll String 2; replaceFirst String 2; split String[] 1-2; toCharArray char[] 0; "
              "concat String 1; matches boolean 1; repeat String 1; chars ? 0; lines ? 0; intern String 0; "
              "codePointAt int 1; getBytes ? 0-1; hashCode int 0; toString String 0; "
              "*format String 1+; *valueOf String 1-3; *join String 1+; *copyValueOf String 1-3",
    'StringBuilder': "append StringBuilder 1-3; insert StringBuilder 2-4; reverse StringBuilder 0; "
                     "toString String 0; length int 0; charAt char 1; setCharAt void 2; "
                     "deleteCharAt StringBuilder 1; delete StringBuilder 2; replace StringBuilder 3; "
                     "indexOf int 1-2; lastIndexOf int 1-2; setLength void 1; substring String 1-2; "
                     "isEmpty boolean 0; capacity int 0; chars ? 0",
    'StringBuffer': "append StringBuffer 1-3; insert StringBuffer 2-4; reverse StringBuffer 0; "
                    "toString String 0; length int 0; charAt char 1; setCharAt void 2; "
                    "deleteCharAt StringBuffer 1; delete StringBuffer 2; replace StringBuffer 3; "
                    "indexOf int 1-2; setLength void 1; substring String 1-2",
    'PrintStream': "print void 1; println void 0-1; printf PrintStream 1+; format PrintStream 1+; "
                   "flush void 0; close void 0; write void 1-3",
    'System': "*currentTimeMillis long 0; *nanoTime long 0; *exit void 1; *arraycopy void 5; "
              "*lineSeparator String 0; *getProperty String 1-2; *getenv String 0-1; *gc void 0; "
              "*identityHashCode int 1",
    'Math': "*abs NUM 1; *max NUM 2; *min NUM 2; *pow double 2; *sqrt double 1; *cbrt double 1; "
            "*random double 0; *round long 1; *floor double 1; *ceil double 1; *rint double 1; "
            "*sin double 1; *cos double 1; *tan double 1; *asin double 1; *acos double 1; "
            "*atan double 1; *atan2 double 2; *log double 1; *log10 double 1; *exp double 1; "
            "*hypot double 2; *toRadians double 1; *toDegrees double 1; *signum NUM 1; "
            "*floorDiv NUM 2; *floorMod NUM 2; *addExact NUM 2; *multiplyExact NUM 2",
    'Integer': "*parseInt int 1-2; *valueOf Integer 1-2; *toString String 1-2; *compare int 2; "
               "*max int 2; *min int 2; *sum int 2; *toBinaryString String 1; *toHexString String 1; "
               "*toOctalString String 1; *signum int 1; *bitCount int 1; *reverse int 1; "
               "intValue int 0; doubleValue double 0; longValue long 0; floatValue float 0; "
               "compareTo int 1; equals boolean 1; hashCode int 0; toString String 0",
    'Long': "*parseLong long 1-2; *valueOf Long 1-2; *toString String 1-2; *compare int 2; "
            "*max long 2; *min long 2; *sum long 2; longValue long 0; intValue int 0; "
            "doubleValue double 0; compareTo int 1; equals boolean 1; toString String 0",
    'Double': "*parseDouble double 1; *valueOf Double 1; *toString String 1; *compare int 2; "
              "*isNaN boolean 1; *isInfinite boolean 1; *max double 2; *min double 2; *sum double 2; "
              "doubleValue double 0; intValue int 0; longValue long 0; floatValue float 0; "
              "isNaN boolean 0; isInfinite boolean 0; compareTo int 1; equals boolean 1; toString String 0",
    'Float': "*parseFloat float 1; *valueOf Float 1; *toString String 1; *compare int 2; "
             "*isNaN boolean 1; floatValue float 0; doubleValue double 0; intValue int 0; "
             "compareTo int 1; equals boolean 1; toString String 0",
    'Short': "*parseShort short 1-2; *valueOf Short 1-2; *toString String 1; shortValue short 0; "
             "intValue int 0; compareTo int 1; equals boolean 1",
    'Byte': "*parseByte byte 1-2; *valueOf Byte 1-2; *toString String 1; byteValue byte 0; "
            "intValue int 0; compareTo int 1; equals boolean 1",
    'Boolean': "*parseBoolean boolean 1; *valueOf Boolean 1; *toString String 1; *compare int 2; "
               "*logicalAnd boolean 2; *logicalOr boolean 2; *logicalXor boolean 2; "
               "booleanValue boolean 0; compareTo int 1; equals boolean 1; toString String 0",
    'Character': "*isDigit boolean 1; *isLetter boolean 1; *isLetterOrDigit boolean 1; "
                 "*isAlphabetic boolean 1; *isUpperCase boolean 1; *isLowerCase boolean 1; "
                 "*isWhitespace boolean 1; *isSpaceChar boolean 1; *toUpperCase char 1; "
                 "*toLowerCase char 1; *getNumericValue int 1; *toString String 1; "
                 "*valueOf Character 1; *toChars char[] 1; *digit int 2; *forDigit char 2; "
                 "*compare int 2; charValue char 0; compareTo int 1; equals boolean 1; toString String 0",
    'Scanner': "nextInt int 0-1; nextLine String 0; next String 0-1; nextDouble double 0; "
               "nextFloat float 0; nextLong long 0-1; nextBoolean boolean 0; nextShort short 0-1; "
               "nextByte byte 0-1; hasNext boolean 0-1; hasNextInt boolean 0-1; hasNextLine boolean 0; "
               "hasNextDouble boolean 0; hasNextLong boolean 0-1; hasNextBoolean boolean 0; "
               "close void 0; useDelimiter Scanner 1; skip Scanner 1",
    'Random': "nextInt int 0-2; nextDouble double 0-2; nextBoolean boolean 0; nextLong long 0-2; "
              "nextFloat float 0-2; nextGaussian double 0-2; ints ? 0+; doubles ? 0+; setSeed void 1",
    'Iterable': "forEach void 1; iterator Iterator 0; spliterator ? 0",
    'Iterator': "hasNext boolean 0; next E 0; remove void 0",
    'Collection': "add boolean 1; addAll boolean 1; remove boolean 1; removeAll boolean 1; "
                  "contains boolean 1; containsAll boolean 1; size int 0; isEmpty boolean 0; "
                  "clear void 0; stream Stream 0; toArray ? 0-1; removeIf boolean 1; retainAll boolean 1",
    'List': "add ? 1-2; addAll boolean 1-2; get E 1; set E 2; remove ? 1; indexOf int 1; "
            "lastIndexOf int 1; sort void 1; subList SELF 2; replaceAll void 1; listIterator ? 0-1; "
            "addFirst void 1; addLast void 1; getFirst E 0; getLast E 0; removeFirst E 0; "
            "removeLast E 0; equals boolean 1; hashCode int 0; reversed SELF 0; *of ? 0+; *copyOf ? 1",
    'Vector': "addElement void 1; elementAt E 1; firstElement E 0; lastElement E 0; capacity int 0",
    'Stack': "push E 1; pop E 0; peek E 0; empty boolean 0; search int 1",
    'Queue': "offer boolean 1; poll E 0; peek E 0; element E 0; remove ? 0-1",
    'Deque': "push void 1; pop E 0; offerFirst boolean 1; offerLast boolean 1; pollFirst E 0; "
             "pollLast E 0; peekFirst E 0; peekLast E 0; addFirst void 1; addLast void 1; "
             "removeFirst E 0; removeLast E 0; getFirst E 0; getLast E 0; descendingIterator ? 0",
    'Set': "*of ? 0+; *copyOf ? 1",
    'TreeSet': "first E 0; last E 0; floor E 1; ceiling E 1; higher E 1; lower E 1; "
               "pollFirst E 0; pollLast E 0; headSet ? 1-2; tailSet ? 1-2; subSet ? 2-4",
    'Map': "put V 2; get V 1; getOrDefault V 2; containsKey boolean 1; containsValue boolean 1; "
           "remove ? 1-2; size int 0; isEmpty boolean 0; clear void 0; keySet ? 0; values ? 0; "
           "entrySet ? 0; putIfAbsent V 2; forEach void 1; merge V 3; compute V 2; "
           "computeIfAbsent V 2; computeIfPresent V 2; putAll void 1; replace ? 2-3; "
           "replaceAll void 1; equals boolean 1; hashCode int 0; *of ? 0+; *entry ? 2",
    'TreeMap': "firstKey K 0; lastKey K 0; floorKey K 1; ceilingKey K 1; higherKey K 1; "
               "lowerKey K 1; firstEntry ? 0; lastEntry ? 0; headMap ? 1-2; tailMap ? 1-2; "
               "pollFirstEntry ? 0; pollLastEntry ? 0; descendingMap ? 0",
    'Arrays': "*sort void 1-4; *toString String 1; *deepToString String 1; *fill void 2-4; "
              "*asList ? 0+; *copyOf ? 2; *copyOfRange ? 3; *equals boolean 2; *deepEquals boolean 2; "
              "*binarySearch int 2-5; *stream ? 1-3; *hashCode int 1; *setAll void 2",
    'Collections': "*sort void 1-2; *reverse void 1; *shuffle void 1-2; *max ? 1-2; *min ? 1-2; "
                   "*swap void 3; *unmodifiableList ? 1; *unmodifiableSet ? 1; *unmodifiableMap ? 1; "
                   "*emptyList ? 0; *emptyMap ? 0; *emptySet ? 0; *frequency int 2; *addAll boolean 2+; "
                   "*reverseOrder ? 0-1; *nCopies ? 2; *singletonList ? 1; *fill void 2",
    'Objects': "*equals boolean 2; *hash int 0+; *hashCode int 1; *isNull boolean 1; "
               "*nonNull boolean 1; *requireNonNull ? 1-2; *toString String 1-2; "
               "*requireNonNullElse ? 2",
    'Throwable': "getMessage String 0; getLocalizedMessage String 0; printStackTrace void 0-1; "
                 "getCause Throwable 0; toString String 0; getStackTrace ? 0; initCause Throwable 1; "
                 "addSuppressed void 1",
    'Thread': "*sleep void 1-2; *currentThread Thread 0; start void 0; join void 0-2; run void 0; "
              "interrupt void 0; isAlive boolean 0; getName String 0; setName void 1; "
              "setDaemon void 1; isInterrupted boolean 0; getId long 0",
    'Runnable': "run void 0",
    'Comparable': "compareTo int 1",
    'Comparator': "compare int 2; reversed ? 0; thenComparing ? 1-2; *comparing ? 1-2; "
                  "*comparingInt ? 1; *comparingDouble ? 1; *naturalOrder ? 0; *reverseOrder ? 0",
    'CharSequence': "length int 0; charAt char 1; subSequence ? 2; toString String 0; isEmpty boolean 0",
    'AutoCloseable': "close void 0",
    'Closeable': "close void 0",
}


def _parse(spec):
    table = {}
    for part in spec.split(';'):
        part = part.strip()
        if not part:
            continue
        name, ret, arity = part.split()
        static = name.startswith('*')
        name = name.lstrip('*')
        if arity.endswith('+'):
            lo, hi = int(arity[:-1]), None
        elif '-' in arity:
            lo, hi = (int(x) for x in arity.split('-'))
        else:
            lo = hi = int(arity)
        table[name] = (ret, lo, hi, static)
    return table


METHODS = {cls: _parse(spec) for cls, spec in _SPECS.items()}

CTORS = {
    'Scanner': (1, 2), 'Random': (0, 1), 'StringBuilder': (0, 1), 'StringBuffer': (0, 1),
    'ArrayList': (0, 1), 'LinkedList': (0, 1), 'HashMap': (0, 2), 'LinkedHashMap': (0, 3),
    'TreeMap': (0, 1), 'HashSet': (0, 2), 'LinkedHashSet': (0, 2), 'TreeSet': (0, 1),
    'ArrayDeque': (0, 1), 'PriorityQueue': (0, 2), 'Stack': (0, 0), 'Vector': (0, 2),
    'Object': (0, 0), 'Thread': (0, 3), 'String': (0, 3), 'File': (1, 2),
    'Throwable': (0, 2), 'Exception': (0, 2), 'RuntimeException': (0, 2), 'Error': (0, 2),
    'IllegalArgumentException': (0, 2), 'IllegalStateException': (0, 2),
    'ArithmeticException': (0, 1), 'NullPointerException': (0, 1),
    'IndexOutOfBoundsException': (0, 1), 'ArrayIndexOutOfBoundsException': (0, 1),
    'NumberFormatException': (0, 1), 'UnsupportedOperationException': (0, 2),
    'IOException': (0, 2), 'FileNotFoundException': (0, 1), 'InputMismatchException': (0, 1),
    'NoSuchElementException': (0, 2), 'InterruptedException': (0, 1),
}

ABSTRACT = {
    'Runnable': (('run', 0),), 'Comparable': (('compareTo', 1),), 'Comparator': (('compare', 2),),
    'Iterable': (('iterator', 0),), 'AutoCloseable': (('close', 0),), 'Closeable': (('close', 0),),
    'Iterator': (('hasNext', 0), ('next', 0)),
}

NON_INSTANTIABLE = frozenset({'Math', 'System', 'Arrays', 'Collections', 'Objects', 'Number'})

FINAL_CLASSES = frozenset({
    'String', 'Integer', 'Double', 'Float', 'Long', 'Short', 'Byte', 'Character', 'Boolean', 'Math',
    'System', 'StringBuilder', 'StringBuffer', 'Scanner', 'Objects', 'Arrays', 'Collections',
})

STRICT = frozenset({
    'Object', 'String', 'StringBuilder', 'StringBuffer', 'PrintStream', 'System', 'Math', 'Integer',
    'Long', 'Double', 'Float', 'Short', 'Byte', 'Boolean', 'Character', 'Scanner', 'Random',
    'ArrayList', 'LinkedList', 'List', 'Vector', 'Stack', 'Queue', 'Deque', 'ArrayDeque',
    'PriorityQueue', 'Collection', 'Set', 'HashSet', 'TreeSet', 'LinkedHashSet', 'Map', 'HashMap',
    'TreeMap', 'LinkedHashMap', 'Arrays', 'Collections', 'Objects', 'Throwable', 'Thread', 'Iterator',
})


def method(type_name, name):
    return METHODS.get(type_name, {}).get(name)


def field(type_name, name):
    return FIELDS.get(type_name, {}).get(name)


def direct_supers(type_name):
    out = []
    if type_name in PARENT:
        out.append(PARENT[type_name])
    out.extend(IFACES.get(type_name, ()))
    if type_name != 'Object':
        out.append('Object')
    return out
