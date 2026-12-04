class Node:
    def __init__(self, kind, tok=None, **fields):
        self.kind = kind
        self.line = tok.line if tok is not None else 0
        self.column = tok.column if tok is not None else 0
        self.__dict__.update(fields)

    def fields(self):
        return {k: v for k, v in self.__dict__.items() if k not in ('kind', 'line', 'column')}

    def children(self):
        for value in self.fields().values():
            if isinstance(value, Node):
                yield value
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, Node):
                        yield item

    def to_dict(self):
        def convert(value):
            if isinstance(value, Node):
                return value.to_dict()
            if isinstance(value, list):
                return [convert(v) for v in value]
            return value
        out = {'kind': self.kind, 'line': self.line, 'column': self.column}
        for key, value in self.fields().items():
            out[key.rstrip('_')] = convert(value)
        return out

    def __repr__(self):
        return f"Node({self.kind}@{self.line}:{self.column})"
