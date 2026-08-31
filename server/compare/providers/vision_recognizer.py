"""视觉识物 Provider：豆包视觉（intake/llm_rec）。"""


class DoubaoVisionRecognizer:
    name = 'doubao_vision'

    def recognize(self, task) -> dict:
        from compare.intake.llm_rec.recognizer import recognize_task_image

        return recognize_task_image(task)
