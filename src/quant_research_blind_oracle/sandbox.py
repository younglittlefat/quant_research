"""Interpret a small vector-Python grammar. Submitted source never reaches eval or exec."""
import ast
import io
import operator
import os
import subprocess
import sys

import numpy as np

BINARY = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply, ast.Div: np.divide,
          ast.Gt: operator.gt, ast.Lt: operator.lt, ast.GtE: operator.ge, ast.LtE: operator.le}
LIMIT = 2 * 1024**3


def shift(x, periods=1):
    if type(periods) is not int:
        raise ValueError()
    out = np.zeros_like(x)
    if periods == 0:
        return x
    if abs(periods) < len(x):
        if periods > 0:
            out[periods:] = x[:-periods]
        else:
            out[:periods] = x[-periods:]
    return out


def rolling_mean(x, window):
    if type(window) is not int or not 1 <= window <= len(x):
        raise ValueError()
    out = np.full(x.shape, np.nan)
    out[window-1:] = np.lib.stride_tricks.sliding_window_view(x, window, axis=0).mean(axis=-1)
    return out


OPS = dict(shift=shift, rolling_mean=rolling_mean, abs=np.abs, mean=np.mean, std=np.std,
           minimum=np.minimum, maximum=np.maximum, where=np.where, fillna=lambda x, v: np.where(np.isnan(x), v, x))


class SignalFailure(Exception):
    pass


def score(tree, tensor, shape):
    name = tree.args.args[0].arg
    variables = {}

    def expr(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.Name) and node.id in variables:
            return variables[node.id]
        if (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == name
                and isinstance(node.slice, ast.Constant) and node.slice.value in tensor):
            return tensor[node.slice.value]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -expr(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in BINARY:
            return BINARY[type(node.op)](expr(node.left), expr(node.right))
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in BINARY:
            return BINARY[type(node.ops[0])](expr(node.left), expr(node.comparators[0]))
        if isinstance(node, ast.Call) and not node.keywords:
            method = isinstance(node.func, ast.Attribute)
            op = node.func.attr if method else getattr(node.func, "id", None)
            if op in OPS:
                args = [node.func.value, *node.args] if method else node.args
                # Never pass user arguments into numpy's optional out/dtype parameters.
                arity = {"shift": (1, 2), "rolling_mean": (2,), "mean": (1,), "std": (1,),
                         "abs": (1,), "minimum": (2,), "maximum": (2,), "where": (3,), "fillna": (2,)}
                if len(args) in arity[op]:
                    return OPS[op](*(expr(arg) for arg in args))
        raise PermissionError()

    for stmt in tree.body:
        try:
            if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
                variables[stmt.targets[0].id] = expr(stmt.value)
            elif isinstance(stmt, ast.Return):
                out = np.ascontiguousarray(expr(stmt.value), dtype="<f8")
                if out.shape != shape or not np.isfinite(out).all():
                    raise ValueError()
                return out
            elif isinstance(stmt, ast.Raise) and isinstance(stmt.exc, ast.Call) and getattr(stmt.exc.func, "id", "") == "ValueError":
                raise ValueError()  # never evaluate an exception message
            elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call) and getattr(stmt.value.func, "id", "") == "print":
                continue
            else:
                raise PermissionError()
        except Exception as exc:
            category = type(exc).__name__
            if category not in {"PermissionError", "MemoryError", "TypeError", "ValueError", "FloatingPointError"}:
                category = "ValueError"
            raise SignalFailure(f"SIGNAL_{category}:{stmt.lineno}") from None
    raise SignalFailure("SIGNAL_ValueError:1")


def worker():
    request = io.BytesIO(sys.stdin.buffer.read())
    with np.load(request, allow_pickle=False) as data:
        code, seed, offset = str(data["source"]), int(data["seed"]), int(data["offset"])
        features = {k: data[k].astype(float, copy=False) for k in data.files if k not in ("source", "seed", "offset")}
    rng = np.random.default_rng(seed)
    shape = next(iter(features.values())).shape
    features["t"] = np.broadcast_to(np.arange(offset, offset + shape[0])[:, None], shape)

    def audit(event, args):
        if event in {"open", "import", "os.system", "subprocess.Popen"} or event.startswith("socket."):
            raise PermissionError()
    sys.addaudithook(audit)
    try:
        module = ast.parse(code)
    except SyntaxError as exc:
        raise SignalFailure(f"SIGNAL_SyntaxError:{exc.lineno or 1}") from None
    if len(module.body) != 1 or not isinstance(module.body[0], ast.FunctionDef):
        raise SignalFailure("SIGNAL_PermissionError:1")
    tree = module.body[0]
    if (tree.name != "f" or len(tree.args.args) != 1 or tree.decorator_list or tree.args.defaults
            or tree.args.kwonlyargs or tree.args.posonlyargs or tree.args.vararg or tree.args.kwarg
            or tree.returns or tree.args.args[0].annotation or len(list(ast.walk(tree))) > 512):
        raise SignalFailure("SIGNAL_PermissionError:1")
    base = score(tree, features, shape)
    for cutoff in rng.choice(shape[0]-1, min(4, shape[0]-1), replace=False):
        changed = {}
        for key, original in features.items():
            a = original.copy()
            tail = a[cutoff+1:]
            if key == "t":
                tail += rng.integers(1, 100000)
            else:
                tail[:] = rng.normal(size=tail.shape) * 11
            changed[key] = a
        result = score(tree, changed, shape)
        if result[:cutoff+1].tobytes() != base[:cutoff+1].tobytes():
            raise SignalFailure("FUTURE_DEPENDENCE")
    sys.stdout.buffer.write(b"O" + base.tobytes())


def run_signal(code, tensor, seed, timeout=30):
    from .schema import OracleError, require
    require(isinstance(code, str) and len(code) <= 8192, "INVALID_SUBMISSION")
    request = io.BytesIO()
    np.savez(request, source=code, seed=seed, offset=tensor.offset, **tensor.features)
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
    env["OPENBLAS_NUM_THREADS"] = env["MKL_NUM_THREADS"] = "1"
    guard = None
    with subprocess.Popen([sys.executable, "-I", "-B", os.path.abspath(__file__)], env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
        try:
            if os.name == "nt":
                from quant_research.adapters.placement import MemoryGuard
                guard = MemoryGuard(LIMIT)
                guard.add(proc.pid)
                require(guard.status == "applied", "SANDBOX_LIMIT")
            output, _ = proc.communicate(request.getvalue(), timeout=timeout)
        except subprocess.TimeoutExpired:
            raise OracleError("SANDBOX_TIMEOUT") from None
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if guard:
                guard.close()
    require(proc.returncode == 0 and output, "SANDBOX_FAILED")
    if output[:1] == b"E":
        raise OracleError(output[1:].decode("ascii"))
    shape = next(iter(tensor.features.values())).shape
    require(output[:1] == b"O" and len(output) == np.prod(shape)*8+1, "SANDBOX_FAILED")
    return np.frombuffer(output, "<f8", offset=1).reshape(shape)


if __name__ == "__main__":
    if os.name == "posix":
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (LIMIT, LIMIT))
        resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    try:
        worker()
    except SignalFailure as failure:
        sys.stdout.buffer.write(b"E" + str(failure).encode("ascii"))
    except Exception:
        sys.stdout.buffer.write(b"ESANDBOX_FAILED")
