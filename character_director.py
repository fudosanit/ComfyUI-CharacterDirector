import hashlib
import re

from comfy_api.latest import ComfyExtension, io
from typing_extensions import override


# 各セクションの指示文（ノード上のパラメータで上書き可能）
DEFAULT_DIALOGUE_INSTRUCTION = "キャラの場面にふさわしいセリフ。日本語、1〜2文。"
DEFAULT_SFX_INSTRUCTION = "MMAudio用プロンプト。英語、短い名詞句。例: rain hitting window, distant thunder"
DEFAULT_VIDEO_INSTRUCTION = "image-to-video用プロンプト。英語。カメラワーク・キャラクター自身の動き、キャラクターがされている行為の描写・雰囲気を記述"


def build_prompt(situation, variation_id, dialogue_instruction, sfx_instruction, video_instruction):
    """状況・変動ID・各セクション指示文から最終プロンプトを組み立てる。

    ユーザー入力に { } が含まれても壊れないよう str.format は使わず連結する。
    """
    return (
        "あなたは映像演出アシスタントです。添付画像のキャラクターと、以下の状況を踏まえて出力してください。\n\n"
        "状況: " + situation + "\n\n"
        "バリエーションID: " + variation_id + "\n"
        "（このIDが変わるたびに、セリフ・効果音・映像表現に明確な変化をつけること。"
        "同じIDなら同じ出力を返すこと。ID自体は絶対に出力に含めないこと。）\n\n"
        "必ず次の形式だけで出力すること。前置きや説明は禁止。\n\n"
        "[DIALOGUE]\n(" + dialogue_instruction + ")\n[/DIALOGUE]\n"
        "[SFX]\n(" + sfx_instruction + ")\n[/SFX]\n"
        "[VIDEO]\n(" + video_instruction + ")\n[/VIDEO]"
    )


def _extract(text, tag):
    """[TAG]...[/TAG] の中身を取り出す。見つからなければ空文字。"""
    pattern = r"\[" + tag + r"\]([\s\S]*?)\[/" + tag + r"\]"
    m = re.search(pattern, text, re.IGNORECASE)
    return m.group(1).strip() if m else ""


def _variation_id(seed):
    """seed から一意に定まる短い変動ID（16進8桁）。seedが変われば必ず変わる。"""
    return hashlib.sha256(str(seed).encode("utf-8")).hexdigest()[:8]


class CharacterDirector(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        sampling_options = [
            io.DynamicCombo.Option(
                key="on",
                inputs=[
                    io.Float.Input("temperature", default=0.8, min=0.01, max=2.0, step=0.000001),
                    io.Int.Input("top_k", default=64, min=0, max=1000),
                    io.Float.Input("top_p", default=0.95, min=0.0, max=1.0, step=0.01),
                    io.Float.Input("min_p", default=0.02, min=0.0, max=1.0, step=0.01),
                    io.Float.Input("repetition_penalty", default=1.05, min=0.0, max=5.0, step=0.01),
                    io.Float.Input("presence_penalty", optional=True, default=0.0, min=0.0, max=5.0, step=0.01),
                ]
            ),
            io.DynamicCombo.Option(key="off", inputs=[]),
        ]

        return io.Schema(
            node_id="CharacterDirector",
            display_name="Character Director (Dialogue/SFX/Video)",
            category="text",
            search_aliases=["LLM", "gemma", "dialogue", "i2v", "sfx"],
            inputs=[
                io.Clip.Input("clip"),
                io.String.Input("situation", multiline=True, dynamic_prompts=True, default="",
                                tooltip="状況説明のテキスト。プロンプトの「状況:」部分に埋め込まれます。"),
                io.Image.Input("image", optional=True, tooltip="キャラクター画像。"),
                io.Int.Input("seed", default=0, min=0, max=0xffffffffffffffff, control_after_generate=True,
                             tooltip="生成のばらつきを決めるシード。値からプロンプトにバリエーションIDを埋め込むため、変えるとセリフ等が必ず変化します。"),
                io.String.Input("dialogue_instruction", multiline=True, default=DEFAULT_DIALOGUE_INSTRUCTION,
                                tooltip="[DIALOGUE] セクションの指示文。セリフの言語・文数・絵文字ルールなどを指定します。"),
                io.String.Input("sfx_instruction", multiline=True, default=DEFAULT_SFX_INSTRUCTION,
                                tooltip="[SFX] セクションの指示文。効果音プロンプトの形式を指定します。"),
                io.String.Input("video_instruction", multiline=True, default=DEFAULT_VIDEO_INSTRUCTION,
                                tooltip="[VIDEO] セクションの指示文。i2v用プロンプトの記述内容を指定します。"),
                io.Int.Input("max_length", default=1024, min=1, max=2048),
                io.DynamicCombo.Input("sampling_mode", options=sampling_options, display_name="Sampling Mode"),
                io.Boolean.Input("thinking", optional=True, default=False,
                                 tooltip="モデルが対応していれば思考モードで動作します。"),
                io.Boolean.Input("use_default_template", optional=True, default=True,
                                 tooltip="モデル組み込みのシステムプロンプト/テンプレートを使用します。", advanced=True),
            ],
            outputs=[
                io.String.Output(display_name="dialogue"),
                io.String.Output(display_name="sfx"),
                io.String.Output(display_name="video_prompt"),
            ],
        )

    @classmethod
    def execute(cls, clip, situation, seed, dialogue_instruction, sfx_instruction, video_instruction,
                max_length, sampling_mode, image=None,
                thinking=False, use_default_template=True) -> io.NodeOutput:
        prompt = build_prompt(situation, _variation_id(seed),
                              dialogue_instruction, sfx_instruction, video_instruction)

        tokens = clip.tokenize(prompt, image=image, skip_template=not use_default_template,
                               min_length=1, thinking=thinking)

        do_sample = sampling_mode.get("sampling_mode") == "on"
        temperature = sampling_mode.get("temperature", 1.0)
        top_k = sampling_mode.get("top_k", 50)
        top_p = sampling_mode.get("top_p", 1.0)
        min_p = sampling_mode.get("min_p", 0.0)
        repetition_penalty = sampling_mode.get("repetition_penalty", 1.0)
        presence_penalty = sampling_mode.get("presence_penalty", 0.0)

        generated_ids = clip.generate(
            tokens,
            do_sample=do_sample,
            max_length=max_length,
            temperature=temperature,
            top_k=top_k,
            top_p=top_p,
            min_p=min_p,
            repetition_penalty=repetition_penalty,
            presence_penalty=presence_penalty,
            seed=seed,
        )

        generated_text = clip.decode(generated_ids)

        dialogue = _extract(generated_text, "DIALOGUE")
        sfx = _extract(generated_text, "SFX")
        video_prompt = _extract(generated_text, "VIDEO")

        return io.NodeOutput(dialogue, sfx, video_prompt)


class CharacterDirectorExtension(ComfyExtension):
    @override
    async def get_node_list(self) -> list[type[io.ComfyNode]]:
        return [CharacterDirector]


async def comfy_entrypoint() -> CharacterDirectorExtension:
    return CharacterDirectorExtension()
