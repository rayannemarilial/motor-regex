from string import ascii_uppercase, ascii_lowercase, digits

EPS = "ε"  


class Parser:
    def __init__(self, texto):
        self.t = texto
        self.i = 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def eat(self):
        c = self.t[self.i]
        self.i += 1
        return c

    def parse(self):
        no = self.expr()
        if self.peek() is not None:
            raise ValueError(f"Símbolo inesperado '{self.peek()}' na posição {self.i}")
        return no

    def expr(self):
        no = self.termo()
        while self.peek() == "|":          
            self.eat()
            no = ("alt", no, self.termo())
        return no

    def termo(self):
        no = None
        while self.peek() not in (None, "|", ")"):
            f = self.fator()
            no = f if no is None else ("cat", no, f)   
        return no if no is not None else ("eps",)       

    def fator(self):
        no = self.atomo()
        while self.peek() == "*":          
            self.eat()
            no = ("star", no)
        return no

    def atomo(self):
        c = self.peek()
        if c == "(":
            self.eat()
            no = self.expr()
            if self.peek() != ")":
                raise ValueError("Parêntese '(' sem o ')' correspondente")
            self.eat()
            return no
        if c == "\\":                       
            self.eat()
            if self.peek() is None:
                raise ValueError("Barra '\\' no fim da expressão")
            return ("char", self.eat())
        if c == "*":
            raise ValueError("'*' sem operando")
        return ("char", self.eat())


def para_texto(no):
    """Reconstrói a regex (totalmente parentesada) de um nó — usado nos rótulos."""
    t = no[0]
    if t == "char":
        return no[1]
    if t == "eps":
        return EPS
    if t == "star":
        return f"({para_texto(no[1])})*"
    if t == "cat":
        return para_texto(no[1]) + para_texto(no[2])
    return f"({para_texto(no[1])}|{para_texto(no[2])})"


def imprimir_arvore(no, prefixo="", ultimo=True):
    """Desenha a árvore sintática no terminal."""
    nomes = {"alt": "| (união)", "cat": ". (concatenação)",
             "star": "* (Kleene)", "eps": "ε"}
    t = no[0]
    rotulo = f"'{no[1]}'" if t == "char" else nomes[t]
    print(prefixo + ("└── " if ultimo else "├── ") + rotulo)
    filhos = no[1:] if t in ("alt", "cat", "star") else []
    for k, f in enumerate(filhos):
        imprimir_arvore(f, prefixo + ("    " if ultimo else "│   "), k == len(filhos) - 1)




class AFN:
    def __init__(self):
        self.n = 0             
        self.delta = {}         
        self.inicio = None      
        self.final = None       
        self.sub = []           

    @property
    def Q(self):
        return set(range(self.n))

    @property
    def sigma(self):
        return {s for (_, s) in self.delta if s != EPS}

    def novo_estado(self):
        self.n += 1
        return self.n - 1

    def add(self, origem, simbolo, destino):
        self.delta.setdefault((origem, simbolo), set()).add(destino)

    

    def construir(self, no):
        """Devolve (início, fim) da sub-máquina do nó, seguindo os moldes de Thompson."""
        t = no[0]
        if t in ("char", "eps"):                     
            s, a = self.novo_estado(), self.novo_estado()
            self.add(s, no[1] if t == "char" else EPS, a)
        elif t == "cat":                             
            s1, a1 = self.construir(no[1])
            s2, a2 = self.construir(no[2])
            self.add(a1, EPS, s2)                     
            s, a = s1, a2
        elif t == "alt":                             
            s1, a1 = self.construir(no[1])
            s2, a2 = self.construir(no[2])
            s, a = self.novo_estado(), self.novo_estado()
            self.add(s, EPS, s1)
            self.add(s, EPS, s2)
            self.add(a1, EPS, a)
            self.add(a2, EPS, a)
        else:                                        
            s1, a1 = self.construir(no[1])
            s, a = self.novo_estado(), self.novo_estado()
            self.add(s, EPS, s1)                      
            self.add(s, EPS, a)                       
            self.add(a1, EPS, s1)                     
            self.add(a1, EPS, a)                      
        self.sub.append((para_texto(no), s, a))
        return s, a

    

    def fecho_eps(self, estados):
        """Fecho-ε: todos os estados alcançáveis só por transições ε."""
        pilha, fecho = list(estados), set(estados)
        while pilha:
            q = pilha.pop()
            for p in self.delta.get((q, EPS), ()):
                if p not in fecho:
                    fecho.add(p)
                    pilha.append(p)
        return fecho

    def mover(self, estados, c):
        """move(S, c): estados alcançáveis a partir de S lendo c."""
        return {p for q in estados for p in self.delta.get((q, c), ())}

    def reconhece(self, entrada, verbose=False):
        atual = self.fecho_eps({self.inicio})
        if verbose:
            print(f"  início  -> {sorted(atual)}")
        for c in entrada:
            atual = self.fecho_eps(self.mover(atual, c))
            if verbose:
                print(f"  lê '{c}'  -> {sorted(atual)}")
            if not atual:
                break                                  
        return self.final in atual

    

    def tabela(self):
        simbolos = sorted(self.sigma) + [EPS]
        print("  estado".ljust(10) + "".join(s.ljust(12) for s in simbolos))
        for q in range(self.n):
            marca = ("→" if q == self.inicio else " ") + ("*" if q == self.final else " ")
            linha = f"  {marca}q{q}".ljust(10)
            for s in simbolos:
                destinos = sorted(self.delta.get((q, s), ()))
                linha += (",".join(f"q{d}" for d in destinos) or "").ljust(12)
            print(linha)

    def para_dot(self):
        """Gera Graphviz DOT — cole em https://dreampuf.github.io/GraphvizOnline para virar imagem pro Prezi."""
        l = ["digraph AFN {", "  rankdir=LR;", "  node [shape=circle];",
             f"  {self.final} [shape=doublecircle];",
             "  __i [shape=point];", f"  __i -> {self.inicio};"]
        for (o, s), ds in sorted(self.delta.items()):
            for d in sorted(ds):
                l.append(f'  {o} -> {d} [label="{s}"];')
        l.append("}")
        return "\n".join(l)

    def imprimir_submaquinas(self):
        print("  Sub-máquinas de Thompson (ordem de construção):")
        for texto, s, a in self.sub:
            print(f"    {texto:<30} início=q{s}  fim=q{a}")


def compilar(regex):
    """regex (texto) -> (árvore, ε-AFN)"""
    arvore = Parser(regex).parse()
    afn = AFN()
    afn.inicio, afn.final = afn.construir(arvore)
    return arvore, afn




LETRA = "(" + "|".join(ascii_uppercase) + ")"
DIGITO = "(" + "|".join(digits) + ")"
ALNUM = "(" + "|".join(ascii_lowercase + ascii_uppercase + digits) + ")"


PLACA_MERCOSUL = LETRA * 3 + DIGITO + LETRA + DIGITO * 2


EMAIL = ALNUM + ALNUM + "*" + "@" + ALNUM + ALNUM + "*" + r"\." + " (com|org|net)" + r"(\.br|)"




def sessao(regex, mostrar_tabela=True):
    try:
        arvore, afn = compilar(regex)
    except ValueError as e:
        print(f"Erro na expressão: {e}")
        return

    print("\n=== Árvore sintática ===")
    imprimir_arvore(arvore)
    print(f"\n=== ε-AFN: |Q|={afn.n}, q0=q{afn.inicio}, F={{q{afn.final}}}, | Σ|={len(afn.sigma)} ===")
    afn.imprimir_submaquinas() if afn.n <= 40 else print("  (muitos estados; sub-máquinas omitidas)")

    if mostrar_tabela and len(afn.sigma) <= 8:
        print("\n=== Tabela de transição δ ===")
        afn.tabela()

    print("\nDigite entradas para testar. Comandos: ':dot' (exporta grafo), ':sair'")
    while True:
        entrada = input("entrada> ")
        if entrada == ":sair":
            break
        if entrada == ":dot":
            print(afn.para_dot())
            continue
        ok = afn.reconhece(entrada, verbose=True)
        print("  ✔ ACEITA" if ok else "  ✘ REJEITA")


def main():
    while True:
        print("\n=== Motor de Regex (Thompson) ===")
        print("1) Digitar uma regex\n2) Placa Mercosul\n3) E-mail simplificado\n0) Sair")
        op = input("> ").strip()
        if op == "1":
            sessao(input("regex> "))
        elif op == "2":
            sessao(PLACA_MERCOSUL, mostrar_tabela=False)
        elif op == "3":
            sessao(EMAIL, mostrar_tabela=False)
        elif op == "0":
            break


if __name__ == "__main__":
    main()