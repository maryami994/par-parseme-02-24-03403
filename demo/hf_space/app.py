from demo.ui.app import build_demo

# ZeroGPU Spaces require at least one @spaces.GPU-decorated function detected at startup.
# This demo is CPU/precomputed-only (no model inference, no CUDA). The no-op below exists
# only to satisfy ZeroGPU startup detection; it is NOT used by the UI.
try:
    import spaces

    @spaces.GPU(duration=5)
    def _zerogpu_noop(text=""):
        return text
except Exception:
    pass

demo = build_demo()

if __name__ == "__main__":
    demo.launch()
