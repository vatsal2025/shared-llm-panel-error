import ast
import itertools
import math
import operator
import re
from fractions import Fraction


BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
CMP = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge, ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b}
MODULES = {"math": {name: getattr(math, name) for name in ("gcd", "lcm", "sqrt", "log", "log10", "exp", "sin", "cos", "tan", "floor", "ceil", "pi", "e")}, "itertools": {"combinations": itertools.combinations, "permutations": itertools.permutations, "product": itertools.product}, "fractions": {"Fraction": Fraction}}
BUILTINS = {"abs": abs, "min": min, "max": max, "sum": sum, "len": len, "range": range, "list": list, "tuple": tuple, "int": int, "float": float, "str": str, "round": round, "sorted": sorted, "enumerate": enumerate, "zip": zip, "all": all, "any": any}


class Refused(Exception):
    pass


class Returned(Exception):
    def __init__(self, value):
        self.value = value


class BreakLoop(Exception):
    pass


class Value:
    def __init__(self, value, computed=False, elements=None, structure_computed=False):
        self.value = value
        self.computed = computed
        self.elements = elements
        self.structure_computed = structure_computed


class Interpreter:
    def __init__(self):
        self.steps = 0
        self.operations = 0
        self.output = []
        self.depth = 0
        self.control = False
        self.global_scope = {name: Value(value) for name, value in {**BUILTINS, "print": "safe_print"}.items()}

    def tick(self):
        self.steps += 1
        if self.steps > 10000:
            raise Refused("step_limit")

    def bounded(self, value):
        if isinstance(value, int) and value.bit_length() > 10000:
            raise Refused("integer_limit")
        if isinstance(value, (str, list, tuple, range, dict, set)) and len(value) > 10000:
            raise Refused("size_limit")
        return value

    def assign(self, target, value, scope):
        if self.control:
            value = Value(value.value, True, value.elements, True)
        if isinstance(target, ast.Name) and not target.id.startswith("_"):
            self.bounded(value.value)
            scope[target.id] = value
        elif isinstance(target, (ast.Tuple, ast.List)) and len(target.elts) == len(value.value):
            for child, part in zip(target.elts, self.elements(value)):
                self.assign(child, part, scope)
        else:
            raise Refused("assignment")

    def elements(self, value):
        if value.elements is not None:
            return iter(value.elements)
        return (Value(part, value.computed) for part in value.value)

    def controlled(self, nodes, scope, computed):
        previous = self.control
        self.control = previous or computed
        try:
            self.statements(nodes, scope)
        finally:
            self.control = previous

    def expression(self, node, scope):
        self.tick()
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, int, float, bool, type(None))):
            return Value(self.bounded(node.value))
        if isinstance(node, ast.Name) and node.id == "__name__":
            return Value("__main__")
        if isinstance(node, ast.Name) and not node.id.startswith("_"):
            if node.id in scope:
                return scope[node.id]
            if node.id in self.global_scope:
                return self.global_scope[node.id]
            raise Refused("unknown_name")
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            elements = [self.expression(v, scope) for v in node.elts]
            values = [element.value for element in elements]
            result = tuple(values) if isinstance(node, ast.Tuple) else set(values) if isinstance(node, ast.Set) else values
            if isinstance(node, ast.Set):
                elements = [Value(value, any(element.computed for element in elements if element.value == value)) for value in result]
            return Value(result, any(element.computed for element in elements), elements)
        if isinstance(node, (ast.GeneratorExp, ast.SetComp, ast.ListComp)) and len(node.generators) == 1:
            generator = node.generators[0]
            if generator.is_async:
                raise Refused("async_generator")
            values = []
            dependencies = []
            structure_computed = False
            local = dict(scope)
            for value in self.elements(self.expression(generator.iter, scope)):
                self.assign(generator.target, value, local)
                selected = True
                for condition in generator.ifs:
                    evaluated = self.expression(condition, local)
                    structure_computed |= evaluated.computed
                    if not evaluated.value:
                        selected = False
                        break
                if selected:
                    evaluated = self.expression(node.elt, local)
                    values.append(evaluated.value)
                    dependencies.append(evaluated)
                    self.bounded(values)
            result = set(values) if isinstance(node, ast.SetComp) else values
            if isinstance(node, ast.SetComp):
                dependencies = [Value(value, any(element.computed for element in dependencies if element.value == value)) for value in result]
            return Value(result, structure_computed or any(value.computed for value in dependencies), dependencies, structure_computed)
        if isinstance(node, ast.BinOp) and type(node.op) in BIN:
            a, b = self.expression(node.left, scope).value, self.expression(node.right, scope).value
            if not isinstance(a, (int, float, Fraction)) or not isinstance(b, (int, float, Fraction)):
                raise Refused("non_numeric_operation")
            if isinstance(node.op, ast.Pow) and abs(b) > 1000:
                raise Refused("power_limit")
            self.operations += 1
            return Value(self.bounded(BIN[type(node.op)](a, b)), True)
        if isinstance(node, ast.UnaryOp):
            value = self.expression(node.operand, scope)
            functions = {ast.UAdd: operator.pos, ast.USub: operator.neg, ast.Not: operator.not_}
            if type(node.op) not in functions:
                raise Refused("unary_operation")
            return Value(functions[type(node.op)](value.value), value.computed)
        if isinstance(node, ast.BoolOp):
            computed = False
            for value_node in node.values:
                value = self.expression(value_node, scope)
                computed |= value.computed
                if isinstance(node.op, ast.And) and not value.value or isinstance(node.op, ast.Or) and value.value:
                    break
            return Value(value.value, computed, value.elements, value.structure_computed)
        if isinstance(node, ast.Compare):
            left = self.expression(node.left, scope)
            computational = not isinstance(left.value, str) or left.computed
            for op, right_node in zip(node.ops, node.comparators):
                right = self.expression(right_node, scope)
                computational |= right.computed
                if type(op) not in CMP:
                    raise Refused("comparison")
                self.operations += int(computational)
                if not CMP[type(op)](left.value, right.value):
                    return Value(False, computational)
                left = right
            return Value(True, computational)
        if isinstance(node, ast.IfExp):
            condition = self.expression(node.test, scope)
            result = self.expression(node.body if condition.value else node.orelse, scope)
            return Value(result.value, condition.computed or result.computed, result.elements, condition.computed or result.structure_computed)
        if isinstance(node, ast.Attribute):
            evaluated = self.expression(node.value, scope)
            module = evaluated.value
            if isinstance(module, tuple) and len(module) == 2 and module[0] == "module" and node.attr in MODULES[module[1]]:
                return Value(MODULES[module[1]][node.attr])
            if isinstance(module, set) and node.attr == "intersection":
                return Value(("set_intersection", module), evaluated.computed)
            raise Refused("attribute")
        if isinstance(node, ast.JoinedStr):
            values = [self.expression(v, scope) for v in node.values]
            return Value("".join(str(value.value) for value in values), any(value.computed for value in values))
        if isinstance(node, ast.FormattedValue):
            value = self.expression(node.value, scope)
            if node.format_spec is None:
                return Value(str(value.value), value.computed)
            spec = self.expression(node.format_spec, scope).value
            if not re.fullmatch(r"(?:\.[0-9]{1,2})?[fegd]", spec) or not isinstance(value.value, (int, float, Fraction)):
                raise Refused("format_specification")
            return Value(format(value.value, spec), value.computed)
        if isinstance(node, ast.Subscript):
            value = self.expression(node.value, scope)
            index = self.expression(node.slice, scope)
            if not isinstance(value.value, (str, tuple, list, range)) or not isinstance(index.value, int):
                raise Refused("subscript")
            element = value.elements[index.value] if value.elements is not None else Value(value.value[index.value], value.computed)
            return Value(element.value, element.computed or index.computed or value.structure_computed, element.elements, element.structure_computed)
        if isinstance(node, ast.Call):
            function = self.expression(node.func, scope).value
            evaluated = [self.expression(arg, scope) for arg in node.args]
            args = [value.value for value in evaluated]
            evaluated_keywords = {kw.arg: self.expression(kw.value, scope) for kw in node.keywords if kw.arg is not None}
            kwargs = {key: value.value for key, value in evaluated_keywords.items()}
            if len(kwargs) != len(node.keywords):
                raise Refused("keyword_expansion")
            if function == "safe_print":
                if set(kwargs) - {"sep", "end"}:
                    raise Refused("print_arguments")
                computed = self.control or any(value.computed for value in evaluated)
                self.output.append(Value(str(kwargs.get("sep", " ")).join(map(str, args)), computed))
                return Value(None)
            if isinstance(function, tuple) and len(function) == 2 and function[0] == "set_intersection" and isinstance(function[1], set):
                self.operations += 1
                return Value(self.bounded(function[1].intersection(*args)), True)
            if isinstance(function, ast.FunctionDef):
                self.depth += 1
                if self.depth > 30 or function.args.vararg or function.args.kwarg or function.args.defaults or kwargs or len(args) != len(function.args.args):
                    raise Refused("function_arguments")
                local = dict(zip((arg.arg for arg in function.args.args), evaluated))
                try:
                    self.statements(function.body, local)
                except Returned as returned:
                    return returned.value
                finally:
                    self.depth -= 1
                return Value(None)
            approved = list(BUILTINS.values()) + [v for module in MODULES.values() for v in module.values() if callable(v)]
            if function not in approved:
                raise Refused("function")
            if function in (itertools.product, itertools.permutations, itertools.combinations):
                if int(kwargs.get("repeat", 1)) > 6 or any(isinstance(arg, int) and arg > 6 for arg in args[1:]) or any(hasattr(arg, "__len__") and len(arg) > 1000 for arg in args):
                    raise Refused("combinatorial_limit")
                result = list(itertools.islice(function(*args, **kwargs), 1001))
                if len(result) > 1000:
                    raise Refused("combinatorial_limit")
            elif function in (list, tuple) and len(evaluated) == 1:
                elements = list(self.elements(evaluated[0]))
                result = function(value.value for value in elements)
                return Value(self.bounded(result), evaluated[0].computed, elements, evaluated[0].structure_computed)
            else:
                result = function(*args, **kwargs)
            self.operations += int(function not in (str, int, float, list, tuple))
            computed = function not in (str, int, float, list, tuple) or any(value.computed for value in evaluated) or any(value.computed for value in evaluated_keywords.values())
            return Value(self.bounded(result), computed)
        raise Refused("syntax_" + type(node).__name__)

    def statements(self, nodes, scope):
        for node in nodes:
            self.tick()
            if isinstance(node, ast.Assign):
                value = self.expression(node.value, scope)
                for target in node.targets:
                    self.assign(target, value, scope)
            elif isinstance(node, ast.Expr):
                self.expression(node.value, scope)
            elif isinstance(node, ast.If):
                condition = self.expression(node.test, scope)
                self.controlled(node.body if condition.value else node.orelse, scope, condition.computed)
            elif isinstance(node, ast.For):
                try:
                    for value in self.elements(self.expression(node.iter, scope)):
                        self.assign(node.target, value, scope)
                        self.statements(node.body, scope)
                    self.statements(node.orelse, scope)
                except BreakLoop:
                    pass
            elif isinstance(node, ast.While):
                try:
                    while self.expression(node.test, scope).value:
                        self.statements(node.body, scope)
                    self.statements(node.orelse, scope)
                except BreakLoop:
                    pass
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name not in MODULES:
                        raise Refused("import")
                    scope[alias.asname or alias.name] = Value(("module", alias.name))
            elif isinstance(node, ast.ImportFrom):
                if node.module not in MODULES or node.level:
                    raise Refused("import")
                for alias in node.names:
                    if alias.name not in MODULES[node.module]:
                        raise Refused("import_name")
                    scope[alias.asname or alias.name] = Value(MODULES[node.module][alias.name])
            elif isinstance(node, ast.FunctionDef) and not node.decorator_list and not node.name.startswith("_"):
                scope[node.name] = Value(node)
            elif isinstance(node, ast.Return):
                value = self.expression(node.value, scope) if node.value else Value(None)
                raise Returned(Value(value.value, value.computed or self.control, value.elements, value.structure_computed or self.control))
            elif isinstance(node, ast.Break):
                raise BreakLoop()
            elif isinstance(node, ast.Pass):
                continue
            else:
                raise Refused("statement_" + type(node).__name__)


def run(code, timeout=60):
    interpreter = Interpreter()
    try:
        tree = ast.parse(code)
        interpreter.statements(tree.body, interpreter.global_scope)
        lines = [line for line in interpreter.output if line.value.strip()]
        if not lines or not lines[-1].computed:
            return None, "no_computation"
        return lines[-1].value.strip(), ""
    except Exception as exc:
        return None, str(exc) if isinstance(exc, Refused) else type(exc).__name__
