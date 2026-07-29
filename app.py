import io
import os
import re
import streamlit as st
from google import genai

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors

# --- ページのデザイン設定 ---
st.set_page_config(
    page_title="Gemini AI 学習プリント作成アプリ",
    page_icon="✏️",
    layout="centered"
)

st.title("✏️ AI 学習プリント自動作成アプリ")
st.caption("学年・教科・テーマを選ぶだけで、そのまま印刷して使える本格的なプリントを作成します。")

st.divider()

# --- サイドバー：APIキー＆モデル設定 ---
with st.sidebar:
    st.header("⚙️ 設定")
    api_key = st.text_input("Gemini API Key を入力", type="password")
    
    model_name = st.selectbox(
        "使用モデル",
        ["gemini-3.5-flash", "gemini-1.5-flash"]
    )

# --- メイン画面：入力フォーム ---

# 1. 校種・学年・教科の選択（小1〜中3 全教科対応）
col_school, col_grade = st.columns(2)

with col_school:
    school_stage = st.selectbox("🏫 校種を選択", ["小学校", "中学校"])

if school_stage == "小学校":
    grade_options = ["小1", "小2", "小3", "小4", "小5", "小6"]
    subject_options = [
        "国語", "算数", "理科", "社会", "生活",
        "英語(外国語)", "音楽", "図工", "体育", "家庭", "道徳"
    ]
else:
    grade_options = ["中1", "中2", "中3"]
    subject_options = [
        "国語", "数学", "理科", "社会(地理)", "社会(歴史)", "社会(公民)",
        "英語", "音楽", "美術", "保健体育", "技術・家庭", "道徳"
    ]

with col_grade:
    selected_grade = st.selectbox("🎒 学年を選択", grade_options)

selected_subject = st.selectbox("📚 教科を選択", subject_options)

subject_grade = f"{school_stage} {selected_grade} {selected_subject}"

# 2. 範囲・テーマの入力
topic_range = st.text_area(
    "📖 出題範囲・テーマ・文章を入力してください",
    height=100,
    placeholder="例：たしざん、脊椎動物の分類、または問題の元にしたい教科書の文章を入力"
)

# 3. プリント形式・出題形式・難易度・問題数の選択
col1, col2 = st.columns(2)

with col1:
    print_type = st.selectbox(
        "📄 プリント形式を選択",
        [
            "テストプリント（問題 ＋ 解答用紙 ＋ 模範解答）",
            "プリント（問題 ＋ 模範解答）"
        ]
    )
    
    q_type = st.selectbox(
        "📝 出題形式を選択",
        [
            "複合（おまかせミックス）",
            "単語・用語確認（一問一答）",
            "3択問題",
            "記述・考察問題"
        ]
    )

with col2:
    difficulty = st.selectbox(
        "🎯 難易度を選択",
        [
            "普段の確認（基礎・基本）",
            "定期テストレベル（標準）",
            "発展・応用レベル"
        ]
    )
    
    # 50問まで選択可能に変更（※大量作成時の警告付き）
    num_questions = st.number_input(
        "🔢 作成する問題数",
        min_value=1,
        max_value=50,
        value=5,
        step=1
    )
    if num_questions > 20:
        st.caption("⚠️ 20問を超える場合、生成に時間がかかったり文章が途切れる場合があります。")

st.write("") 

# --- LaTeX記号・特殊文字の自動整形（数式バグ防止） ---
def clean_latex_text(text):
    if not text:
        return ""
    text = re.sub(r'\\text\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\frac\{([^}]*)\}\{([^}]*)\}', r'\1/\2', text)
    text = text.replace('$', '')
    text = text.replace('\\', '')
    return text

# --- 日本語フォントのセットアップ ---
def register_japanese_font():
    font_paths = [
        "C:\\Windows\\Fonts\\msgothic.ttc",
        "C:\\Windows\\Fonts\\meiryo.ttc",
        "C:\\Windows\\Fonts\\msmincho.ttc"
    ]
    font_name = "JapaneseFont"
    for path in font_paths:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(font_name, path, subfontIndex=0))
                return font_name
            except Exception:
                continue
    return None

# --- ReportLabによる日本語PDF生成 ---
def build_pdf_document(doc_title, title_subject, topic, diff, main_text, is_answer_sheet=False):
    font_name = register_japanese_font()
    if not font_name:
        raise Exception("Windowsの標準日本語フォントが見つかりませんでした。")

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontName=font_name,
        fontSize=18,
        leading=22,
        textColor=colors.HexColor('#1a5276'),
        spaceAfter=10
    )
    
    meta_style = ParagraphStyle(
        'MetaStyle',
        parent=styles['Normal'],
        fontName=font_name,
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#2c3e50'),
        backColor=colors.HexColor('#eaeded'),
        borderPadding=6,
        spaceAfter=15
    )

    body_style = ParagraphStyle(
        'BodyStyle',
        parent=styles['Normal'],
        fontName=font_name,
        fontSize=10.5,
        leading=16,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=8
    )

    elements = []

    elements.append(Paragraph(doc_title, title_style))
    meta_text = f"<b>対象:</b> {title_subject} &nbsp;&nbsp;|&nbsp;&nbsp; <b>範囲:</b> {topic} &nbsp;&nbsp;|&nbsp;&nbsp; <b>難易度:</b> {diff} &nbsp;&nbsp;|&nbsp;&nbsp; <b>満点:</b> 10点"
    elements.append(Paragraph(meta_text, meta_style))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#3498db'), spaceAfter=15))

    if is_answer_sheet:
        lines = main_text.split('\n')
        for line in lines:
            clean_line = line.strip()
            if not clean_line:
                continue
            
            pts = 1
            pts_match = re.search(r'(\d+(?:\.\d+)?)点', clean_line)
            if pts_match:
                pts = float(pts_match.group(1))

            border_width = 0.8 if pts <= 1 else (1.5 if pts == 2 else 2.5)
            q_label = Paragraph(f"<b>{clean_line}</b>", body_style)
            box_height = 40 if pts <= 1 else (60 if pts == 2 else 90)
            
            box_table = Table([[Paragraph("", body_style)]], colWidths=[480], rowHeights=[box_height])
            box_table.setStyle(TableStyle([
                ('BOX', (0,0), (-1,-1), border_width, colors.HexColor('#2c3e50')),
                ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#fafafa')),
            ]))

            elements.append(q_label)
            elements.append(box_table)
            elements.append(Spacer(1, 10))
    else:
        lines = main_text.split('\n')
        for line in lines:
            clean_line = line.strip()
            if not clean_line:
                elements.append(Spacer(1, 6))
            else:
                safe_line = clean_line.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                elements.append(Paragraph(safe_line, body_style))

    doc.build(elements)
    return buffer.getvalue()


# --- 問題作成ボタン ---
if st.button("🚀 プリントを作成する", type="primary", use_container_width=True):
    if not api_key:
        st.error("左のサイドバーに API Key を入力してください！")
    elif not topic_range:
        st.warning("出題範囲・テーマを入力してください！")
    else:
        try:
            with st.spinner("Geminiが配点・問題・解答欄を考慮してプリントを作成中..."):
                client = genai.Client(api_key=api_key)
                is_test_type = "テストプリント" in print_type
                
                prompt = f"""
あなたは教育のプロフェッショナルな作問担当者です。
以下の【指定条件】に従って、学習用プリントを作成してください。

【指定条件】
- 対象: {subject_grade}
- 出題範囲・テーマ: {topic_range}
- 出題形式: {q_type}
- 難易度設定: {difficulty}
- 問題数: {num_questions}問

【表記・記号ルール（最重要）】
1. LaTeX記号（ドル記号 $ や \\text{{}} などの記号）は絶対に禁止します。
2. 数式や単位は、すべて標準の日本語・英数字テキストで表記してください。（例: 3 : 4、15cm）

【得点・配点に関する絶対ルール】
1. テスト全体の合計得点は**「10点満点」**になるように配分してください。
2. 重要度の高い問題や記述問題には、高い配点を設定してください。
3. すべての問題文の末尾に、必ず配点を明記してください。（例：「〜を何といいますか。（1点）」）

【重要指示】
出力は必ず以下のセクション見出しをそのまま使い、正確に区切って出力してください。

===問題編===
（すべての問題文の末尾に「（〇点）」を明記してください。合計10点）

===回答用紙編===
（以下のような形式で、問番号と配点を1行ずつ記載してください）
問1. 解答欄（1点）
問2. 解答欄（3点）

===模範解答編===
（正解・模範解答と解説を記載してください）
"""
                
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt
                )

            full_text = clean_latex_text(response.text)

            q_part, sheet_part, a_part = "", "", ""
            if "===問題編===" in full_text and "===模範解答編===" in full_text:
                parts = full_text.split("===模範解答編===")
                a_part = parts[1].strip()
                q_and_sheet = parts[0].replace("===問題編===", "")
                if "===回答用紙編===" in q_and_sheet:
                    sub_parts = q_and_sheet.split("===回答用紙編===")
                    q_part = sub_parts[0].strip()
                    sheet_part = sub_parts[1].strip()
                else:
                    q_part = q_and_sheet.strip()
                    sheet_part = "\n".join([f"問{i+1}. 解答欄（1点）" for i in range(num_questions)])
            else:
                q_part = full_text
                sheet_part = "\n".join([f"問{i+1}. 解答欄（1点）" for i in range(num_questions)])
                a_part = full_text

            st.session_state["quiz_q"] = q_part
            st.session_state["quiz_sheet"] = sheet_part
            st.session_state["quiz_a"] = a_part
            st.session_state["quiz_subject"] = subject_grade
            st.session_state["quiz_topic"] = topic_range
            st.session_state["quiz_diff"] = difficulty
            st.session_state["is_test"] = is_test_type

        except Exception as e:
            error_msg = str(e)
            # 503エラーや過負荷（Overloaded）のエラーをキャッチ
            if "503" in error_msg or "overloaded" in error_msg.lower() or "UNAVAILABLE" in error_msg:
                st.error("505エラー　⏳ Geminiが混み合っています。1分ほど待ってから再試行してください。")
            else:
                st.error(f"エラーが発生しました: {e}")

# --- 作成結果の表示と保存エリア ---
if "quiz_q" in st.session_state:
    st.success("プリントデータが作成されました！")
    
    if st.session_state["is_test"]:
        tab1, tab2, tab3 = st.tabs(["📝 問題用紙", "✏️ 回答用紙", "💡 模範解答"])
        with tab1: st.info(st.session_state["quiz_q"])
        with tab2: st.warning(st.session_state["quiz_sheet"])
        with tab3: st.success(st.session_state["quiz_a"])
    else:
        tab1, tab2 = st.tabs(["📝 問題用紙", "💡 模範解答"])
        with tab1: st.info(st.session_state["quiz_q"])
        with tab2: st.success(st.session_state["quiz_a"])

    st.divider()
    st.markdown("### 📄 PDFダウンロード")

    try:
        pdf_q = build_pdf_document("✏️ 確認テスト（問題用紙）", st.session_state["quiz_subject"], st.session_state["quiz_topic"], st.session_state["quiz_diff"], st.session_state["quiz_q"])
        pdf_a = build_pdf_document("📖 確認テスト（模範解答・解説）", st.session_state["quiz_subject"], st.session_state["quiz_topic"], st.session_state["quiz_diff"], st.session_state["quiz_a"])

        if st.session_state["is_test"]:
            pdf_sheet = build_pdf_document("✏️ 確認テスト（回答用紙）", st.session_state["quiz_subject"], st.session_state["quiz_topic"], st.session_state["quiz_diff"], st.session_state["quiz_sheet"], is_answer_sheet=True)
            
            c1, c2, c3 = st.columns(3)
            with c1:
                st.download_button("📥 1. 問題用紙 (PDF)", pdf_q, f"問題_{st.session_state['quiz_subject']}.pdf", "application/pdf", use_container_width=True, type="primary")
            with c2:
                st.download_button("📥 2. 回答用紙 (PDF)", pdf_sheet, f"回答用紙_{st.session_state['quiz_subject']}.pdf", "application/pdf", use_container_width=True)
            with c3:
                st.download_button("📥 3. 模範解答 (PDF)", pdf_a, f"模範解答_{st.session_state['quiz_subject']}.pdf", "application/pdf", use_container_width=True)
        else:
            c1, c2 = st.columns(2)
            with c1:
                st.download_button("📥 1. 問題用紙 (PDF)", pdf_q, f"問題_{st.session_state['quiz_subject']}.pdf", "application/pdf", use_container_width=True, type="primary")
            with c2:
                st.download_button("📥 2. 模範解答 (PDF)", pdf_a, f"模範解答_{st.session_state['quiz_subject']}.pdf", "application/pdf", use_container_width=True)

    except Exception as e:
        st.error(f"PDF生成中にエラーが発生しました: {e}")