"""Interpret a small vector-Python grammar. Submitted source never reaches eval or exec."""
import ast
from hashlib import sha256
import json
import mmap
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


def cs_mean(x):
    """Mean across assets (axis 1), ignoring NaN, broadcast to the original T x N shape."""
    x = np.asarray(x, dtype=float)
    if x.ndim != 2 or np.isinf(x).any():
        raise ValueError()
    # Stable reduction order makes anonymous column permutations bitwise invariant.
    ordered = np.sort(x, axis=1)
    count = np.sum(~np.isnan(ordered), axis=1, keepdims=True)
    total = np.nansum(ordered, axis=1, keepdims=True)
    mean = np.full(total.shape, np.nan)
    np.divide(total, count, out=mean, where=count != 0)
    return np.broadcast_to(mean, x.shape)


def validate_submission_signal(code):
    """Reject ambiguous reductions only at admission; frozen replay keeps its semantics."""
    from .schema import OracleError
    try:
        tree = ast.parse(code)
    except (SyntaxError, RecursionError):
        return  # Preserve the worker's existing syntax failure and budget accounting.
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            op = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
            if op in {"mean", "std"}:
                raise OracleError(f"SIGNAL_PermissionError:{node.lineno}")


# mean/std remain unchanged for frozen definitions, never for new submissions.
OPS = dict(shift=shift, rolling_mean=rolling_mean, cs_mean=cs_mean, abs=np.abs, mean=np.mean, std=np.std,
           minimum=np.minimum, maximum=np.maximum, where=np.where, fillna=lambda x, v: np.where(np.isnan(x), v, x))


class SignalFailure(Exception):
    pass


def _eval_expr(node, name, variables, tensor):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.Name) and node.id in variables:
        return variables[node.id]
    if (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == name
            and isinstance(node.slice, ast.Constant) and node.slice.value in tensor):
        return tensor[node.slice.value]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_eval_expr(node.operand, name, variables, tensor)
    if isinstance(node, ast.BinOp) and type(node.op) in BINARY:
        return BINARY[type(node.op)](_eval_expr(node.left, name, variables, tensor),
                                     _eval_expr(node.right, name, variables, tensor))
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in BINARY:
        return BINARY[type(node.ops[0])](_eval_expr(node.left, name, variables, tensor),
                                         _eval_expr(node.comparators[0], name, variables, tensor))
    if isinstance(node, ast.Call) and not node.keywords:
        method = isinstance(node.func, ast.Attribute)
        op = node.func.attr if method else getattr(node.func, "id", None)
        if op in OPS:
            args = [node.func.value, *node.args] if method else node.args
            # Never pass user arguments into numpy's optional out/dtype parameters.
            arity = {"shift": (1, 2), "rolling_mean": (2,), "cs_mean": (1,), "mean": (1,), "std": (1,),
                     "abs": (1,), "minimum": (2,), "maximum": (2,), "where": (3,), "fillna": (2,)}
            if len(args) in arity[op]:
                return OPS[op](*(_eval_expr(arg, name, variables, tensor) for arg in args))
    raise PermissionError()


def score(tree, tensor, shape):
    name = tree.args.args[0].arg
    variables = {}
    for stmt in tree.body:
        try:
            if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
                variables[stmt.targets[0].id] = _eval_expr(stmt.value, name, variables, tensor)
            elif isinstance(stmt, ast.Return):
                out = np.ascontiguousarray(_eval_expr(stmt.value, name, variables, tensor), dtype="<f8")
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
    code, seed, offset, shape, fd, fingerprints = json.load(sys.stdin.buffer)
    shape = tuple(shape)
    if os.name == "nt":
        import msvcrt
        fd = msvcrt.open_osfhandle(fd, os.O_RDONLY)
    with os.fdopen(fd, "rb") as packet:
        mapped = mmap.mmap(packet.fileno(), 0, access=mmap.ACCESS_READ)
    rng = np.random.default_rng(seed)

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
    used = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    keys = [*fingerprints, "t"]
    features = {}
    for key in fingerprints.keys() & used:
        start, dtype, digest = fingerprints[key]
        a = np.ndarray(shape, dtype=dtype, buffer=mapped, offset=start)
        if sha256(a).hexdigest() != digest:
            raise SignalFailure("SANDBOX_FAILED")
        features[key] = a.astype(float, copy=False)
    if "t" in used:
        features["t"] = np.broadcast_to(np.arange(offset, offset + shape[0])[:, None], shape)
    base = score(tree, features, shape)
    cutoffs = rng.choice(shape[0]-1, min(4, shape[0]-1), replace=False)
    for i, cutoff in enumerate(cutoffs):
        changed = {}
        for key in keys:
            if key not in features:
                if i == len(cutoffs)-1 and not (features.keys() - changed.keys()):
                    break
                # Preserve every subsequent poisoning draw at the original offset.
                if key == "t":
                    rng.integers(1, 100000)
                else:
                    rng.standard_normal((shape[0]-cutoff-1, shape[1]))
                continue
            a = features[key].copy()
            tail = a[cutoff+1:]
            if key == "t":
                tail += rng.integers(1, 100000)
            else:
                tail[:] = rng.normal(size=tail.shape) * 11
            changed[key] = a
        result = score(tree, changed, shape)
        if not np.array_equal(result[:cutoff+1].view(np.uint8), base[:cutoff+1].view(np.uint8)):
            raise SignalFailure("FUTURE_DEPENDENCE")
        del changed, result
    sys.stdout.buffer.write(b"O" + base.tobytes())


def run_signal(code, tensor, seed, timeout=30):
    from .schema import OracleError, require
    require(isinstance(code, str) and len(code) <= 8192, "INVALID_SUBMISSION")
    shape = next(iter(tensor.features.values())).shape
    packet, fingerprints = tensor._worker_input
    fd = packet.fileno()
    descriptors = {} if os.name == "nt" else {"pass_fds": (fd,)}
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
    env["OPENBLAS_NUM_THREADS"] = env["MKL_NUM_THREADS"] = "1"
    guard = None
    with subprocess.Popen([sys.executable, "-I", "-B", os.path.abspath(__file__)], env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **descriptors) as proc:
        try:
            if os.name == "nt":
                from quant_research.adapters.placement import MemoryGuard
                guard = MemoryGuard(LIMIT)
                guard.add(proc.pid)
                require(guard.status == "applied", "SANDBOX_LIMIT")
                import _winapi
                import msvcrt
                process = _winapi.OpenProcess(_winapi.PROCESS_DUP_HANDLE, False, proc.pid)
                try:
                    fd = _winapi.DuplicateHandle(_winapi.GetCurrentProcess(), msvcrt.get_osfhandle(fd),
                                                 process, _winapi.GENERIC_READ, False, 0)
                finally:
                    _winapi.CloseHandle(process)
            request = json.dumps([code, int(seed), tensor.offset, shape, fd, fingerprints]).encode()
            output, _ = proc.communicate(request, timeout=timeout)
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
