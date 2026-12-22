# syntax=docker/dockerfile:1
# 中医药 RAG 智能问答系统 —— GPU 单机部署镜像
# 基础镜像：PyTorch 2.6.0 + CUDA 12.4 + cuDNN 9 运行时（含 Python 与 torch/torchvision）
# 说明：模型权重、向量索引与知识库不打包进镜像，由 docker-compose.yml 以只读卷挂载。
FROM pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    TCM_WEB_HOST=0.0.0.0 \
    TCM_WEB_PORT=7860 \
    GRADIO_TEMP_DIR=/tmp/gradio \
    TZ=Asia/Shanghai

WORKDIR /workspace

# 依赖安装：requirements-docker.txt 是 requirements.txt 的 Linux 子集
# （去掉 Windows 专用 pywin32，以及基础镜像已提供的 torch/torchvision）
COPY requirements-docker.txt /workspace/requirements-docker.txt
RUN pip install --no-cache-dir -r /workspace/requirements-docker.txt

# 仅复制运行所需代码；不复制 models/、data/、outputs/ 等大体积目录
COPY scripts /workspace/scripts

RUN mkdir -p /workspace/outputs/history /tmp/gradio

EXPOSE 7860

# 模型加载约需 1~2 分钟，healthcheck 给出 180 秒启动宽限期
HEALTHCHECK --interval=30s --timeout=10s --start-period=180s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:7860', timeout=5).status==200 else 1)"

CMD ["python", "scripts/web_demo.py"]
