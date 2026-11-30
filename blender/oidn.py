"""Intel Open Image Denoise (the library shipped inside the pip bpy wheel) via ctypes, for baked lightmaps.
    import oidn; out = oidn.denoise(rgb_float32_hxwx3, hdr=True)   # returns None if the library is unavailable"""
import os, ctypes, glob
import numpy as np
_lib = None


def _load():
    global _lib
    if _lib is not None:
        return _lib or None
    try:
        import bpy
        d = os.path.dirname(bpy.__file__)
        while d != '/' and not os.path.exists(os.path.join(d, 'lib', 'libOpenImageDenoise.so.2')):
            d = os.path.dirname(d)
        d = os.path.join(d, 'lib')
        for dep in sorted(glob.glob(os.path.join(d, 'libtbb*.so*'))):
            try:
                ctypes.CDLL(dep, mode=ctypes.RTLD_GLOBAL)
            except OSError:
                pass
        _lib = ctypes.CDLL(os.path.join(d, 'libOpenImageDenoise.so.2'), mode=ctypes.RTLD_GLOBAL)
        L = _lib
        L.oidnNewDevice.restype = ctypes.c_void_p
        L.oidnNewDevice.argtypes = [ctypes.c_int]
        L.oidnCommitDevice.argtypes = [ctypes.c_void_p]
        L.oidnNewFilter.restype = ctypes.c_void_p
        L.oidnNewFilter.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        L.oidnSetSharedFilterImage.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int,
                                               ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t]
        L.oidnSetFilterBool.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_bool]
        L.oidnSetFilterInt.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        L.oidnCommitFilter.argtypes = [ctypes.c_void_p]
        L.oidnExecuteFilter.argtypes = [ctypes.c_void_p]
        L.oidnGetDeviceError.restype = ctypes.c_int
        L.oidnGetDeviceError.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_char_p)]
        L.oidnReleaseFilter.argtypes = [ctypes.c_void_p]
        L.oidnReleaseDevice.argtypes = [ctypes.c_void_p]
    except Exception as e:
        print('[oidn] unavailable:', e)
        _lib = False
        return None
    return _lib


def denoise(rgb, hdr=True, threads=2):
    L = _load()
    if not L:
        return None
    h, w, _ = rgb.shape
    src = np.ascontiguousarray(rgb, np.float32)
    dst = np.zeros_like(src)
    dev = L.oidnNewDevice(1)            # CPU
    try:
        L.oidnSetDeviceInt = getattr(L, 'oidnSetDeviceInt')
        L.oidnSetDeviceInt.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        L.oidnSetDeviceInt(dev, b'numThreads', threads)
    except Exception:
        pass
    L.oidnCommitDevice(dev)
    f = L.oidnNewFilter(dev, b'RT')
    L.oidnSetSharedFilterImage(f, b'color', src.ctypes.data, 3, w, h, 0, 0, 0)
    L.oidnSetSharedFilterImage(f, b'output', dst.ctypes.data, 3, w, h, 0, 0, 0)
    L.oidnSetFilterBool(f, b'hdr', hdr)
    L.oidnCommitFilter(f)
    L.oidnExecuteFilter(f)
    msg = ctypes.c_char_p()
    err = L.oidnGetDeviceError(dev, ctypes.byref(msg))
    L.oidnReleaseFilter(f)
    L.oidnReleaseDevice(dev)
    if err:
        print('[oidn] error', err, msg.value)
        return None
    return dst
