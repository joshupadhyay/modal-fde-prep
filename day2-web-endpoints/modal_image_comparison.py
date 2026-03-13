"""
Day 2, Block 3 — Modal Image comparison

Two approaches to building the same image:
1. modal.Image.from_dockerfile() — converts existing Dockerfile
2. modal.Image.debian_slim().pip_install() — builds from scratch

Run both and compare cold starts.
"""

import modal
import time

app = modal.App("image-comparison")

# Approach 1: From Dockerfile
# Uncomment after creating a simple Dockerfile in this directory
# image_from_dockerfile = modal.Image.from_dockerfile("./Dockerfile.simple")

# Approach 2: From scratch
image_from_scratch = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "fastapi",
        "uvicorn",
        "anthropic",
        "httpx",
    )
)


@app.function(image=image_from_scratch, timeout=60)
def test_from_scratch():
    """Test cold start with image built from scratch."""
    import fastapi
    import anthropic
    return {
        "method": "from_scratch",
        "fastapi_version": fastapi.__version__,
        "anthropic_version": anthropic.__version__,
    }


# @app.function(image=image_from_dockerfile, timeout=60)
# def test_from_dockerfile():
#     """Test cold start with image built from Dockerfile."""
#     import fastapi
#     import anthropic
#     return {
#         "method": "from_dockerfile",
#         "fastapi_version": fastapi.__version__,
#         "anthropic_version": anthropic.__version__,
#     }


@app.local_entrypoint()
def main():
    print("Testing image built from scratch...")
    start = time.time()
    result = test_from_scratch.remote()
    elapsed = time.time() - start
    print(f"  Result: {result}")
    print(f"  Total time (including cold start): {elapsed:.2f}s")

    # Uncomment when Dockerfile approach is ready:
    # print("\nTesting image built from Dockerfile...")
    # start = time.time()
    # result = test_from_dockerfile.remote()
    # elapsed = time.time() - start
    # print(f"  Result: {result}")
    # print(f"  Total time (including cold start): {elapsed:.2f}s")
