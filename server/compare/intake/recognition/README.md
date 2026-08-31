# recognition

**识物**（品类/品牌等）由 `intake/llm_rec` 豆包 Vision 完成；本包只做 **rembg 抠出商品图**，可选 OpenCV 去噪。

权重：自行将 `u2net.onnx` 放到 `weights/rembg/`。

完整说明见 [docs/RECOGNITION.md](../../../../docs/RECOGNITION.md)。

```powershell
# server 目录（统一依赖）
pip install -r requirements.txt
# 默认 INTAKE_SUBJECT_MODE=rembg
```
