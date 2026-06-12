# ComfyUI-CharacterDirector

画像とその場面の状況説明をもとに、LLM（ComfyUI 内蔵の `Generate Text` と同じ仕組み）で次の3つを **一度に** 生成する ComfyUI カスタムノードです。

- **セリフ（TTS 用）** — キャラクターの場面にふさわしい日本語のセリフ
- **効果音（[MMAudio](https://github.com/hkchengrex/MMAudio) 用）** — 英語の短い名詞句プロンプト
- **動画用プロンプト（image-to-video 用）** — 英語の i2v プロンプト

キャラクター画像を 1 枚渡すだけで、TTS・効果音生成・i2v 動画生成それぞれに流し込める素材をまとめて作ることを目的としています。

## 使い方

![使い方](how-to-use.png)

1. `CLIPLoader` で Gemma 系などのテキスト生成対応モデル（例: `gemma4_e4b_it_fp8_scaled.safetensors`）をロードし、`clip` に接続します。
2. `LoadImage` でキャラクター画像を読み込み、`image` に接続します（任意）。
3. `situation` に状況説明を入力します。
4. 出力 `dialogue` / `sfx` / `video_prompt` を、それぞれ TTS・MMAudio・i2v 系のノードへ繋ぎます。

LLM には次の形式で出力させ、`[DIALOGUE]` / `[SFX]` / `[VIDEO]` の各セクションを正規表現で切り出して3出力にしています。

```
[DIALOGUE]
（セリフ）
[/DIALOGUE]
[SFX]
（効果音プロンプト）
[/SFX]
[VIDEO]
（動画用プロンプト）
[/VIDEO]
```

## ノード

**Character Director (Dialogue/SFX/Video)** — カテゴリ: `text`

### 入力

| 名前 | 型 | 説明 |
|---|---|---|
| `clip` | CLIP | テキスト生成対応モデル（Gemma 等） |
| `situation` | STRING | 状況説明。プロンプトの「状況:」部分に埋め込まれます |
| `image` | IMAGE（任意） | キャラクター画像 |
| `seed` | INT | 生成のばらつきを決めるシード（下記参照） |
| `dialogue_instruction` | STRING | `[DIALOGUE]` セクションの指示文 |
| `sfx_instruction` | STRING | `[SFX]` セクションの指示文 |
| `video_instruction` | STRING | `[VIDEO]` セクションの指示文 |
| `max_length` | INT | 最大生成トークン数 |
| `sampling_mode` | — | サンプリング設定（temperature / top_k / top_p / min_p / repetition_penalty / presence_penalty） |
| `thinking` | BOOLEAN | モデルが対応していれば思考モードで動作 |
| `use_default_template` | BOOLEAN | モデル組み込みのテンプレートを使用 |

各セクションの指示文（`*_instruction`）はノード上で自由に書き換えられます。セリフの言語・文数や、絵文字ルールなどを追記して調整できます。

### 出力

| 名前 | 説明 |
|---|---|
| `dialogue` | セリフ（TTS 用） |
| `sfx` | 効果音プロンプト（MMAudio 用） |
| `video_prompt` | 動画用プロンプト（i2v 用） |

## seed について

このノードは出力が厳格な短文フォーマットのため、サンプリングの seed を変えるだけではほぼ同じセリフになりがちです。そこで **seed から一意に決まるバリエーション ID（`sha256(seed)` の先頭8桁）をプロンプトに埋め込み**、入力文字列自体を変えることで生成内容を確実に変化させています。同じ seed なら同じ出力になり、再現性も保てます。

## インストール

ComfyUI の `custom_nodes` ディレクトリに clone してください。

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/fudosanit/ComfyUI-CharacterDirector.git
```

ComfyUI を再起動すると、ノード検索で「Character Director」や「dialogue」「i2v」「sfx」で見つかります。

## 依存

ComfyUI 本体のみ（`Generate Text` ノードと同じ API を利用）。追加の Python パッケージは不要です。テキスト生成対応の CLIP/LLM モデル（Gemma 等）が別途必要です。
