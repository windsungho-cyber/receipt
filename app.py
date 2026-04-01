import streamlit as st
import json
import io
import os
from dotenv import load_dotenv
from google import genai
from PIL import Image
import pandas as pd

# 1. 환경 설정 및 API 키 로드
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")

# 페이지 설정
st.set_page_config(page_title="영수증 자동 처리기", layout="wide", page_icon="📄")

# 사이드바 안내
with st.sidebar:
    st.header("📋 사용 방법")
    st.markdown("""
    1. 영수증 이미지 파일(.jpg, .jpeg, .png)을 업로드합니다.
    2. 여러 파일을 동시에 업로드할 수 있습니다.
    3. **'분석 시작'** 버튼을 클릭합니다.
    4. 분석 결과가 표로 나타나면 확인합니다.
    5. 필요한 경우 **'엑셀 다운로드'** 버튼을 눌러 저장합니다.
    """)
    st.info("API 키는 .env 파일에서 자동으로 읽어옵니다.")

# 제목 및 소개
st.title("📄 영수증 자동 처리기")
st.write("업로드한 영수증 사진에서 날짜, 상호명, 금액 정보를 AI가 자동으로 추출합니다.")

# 파일 업로드 위젯
uploaded_files = st.file_uploader("영수증 이미지 선택", type=["jpg", "jpeg", "png"], accept_multiple_files=True)

if uploaded_files:
    st.success(f"총 {len(uploaded_files)}개의 파일이 선택되었습니다.")

    # 분석 시작 버튼
    if st.button("🚀 분석 시작"):
        if not api_key:
            st.error("API 키가 설정되지 않았습니다. .env 파일을 확인해 주세요.")
        else:
            client = genai.Client(api_key=api_key)
            model_id = "gemini-2.5-flash"
            
            prompt = """이 영수증 이미지를 분석하여 다음 정보를 추출해줘:
            1. 날짜 (YYYY-MM-DD 형식)
            2. 상호명
            3. 공급가액 (숫자만)
            4. 부가세 (숫자만, 없으면 0)
            5. 카테고리 (아래 5개 항목 중 하나로 분류: 식비, 교통비, 사무용품, 숙박비, 기타)

            분류 기준:
            - 식비: 식당, 카페, 빵집, 편의점(식품 구매 시), 배달 등
            - 교통비: 택시, 버스, 지하철, 주유소, 주차장 등
            - 사무용품: 문구점, 다이소, 대형마트(사무품 구매 시) 등
            - 숙박비: 호텔, 모텔, 펜션 등
            - 기타: 위 분류에 해당하지 않는 경우

            결과는 반드시 아래 JSON 형식으로만 응답해줘. 코드 블록(```json) 없이 순수 JSON 텍스트만 출력해줘:
            {
              "date": "날짜",
              "store_name": "상호명",
              "supply_price": "공급가액",
              "vat": "부가세",
              "category": "카테고리"
            }

            영수증이 아니거나 정보를 찾을 수 없는 경우 해당 항목을 "없음" 또는 "알 수 없음"으로 표시해줘.
            """

            results = []
            progress_bar = st.progress(0)
            status_text = st.empty()

            for i, uploaded_file in enumerate(uploaded_files):
                file_name = uploaded_file.name
                status_text.text(f"처리 중: [{i+1}/{len(uploaded_files)}] {file_name}")
                
                try:
                    # 이미지 로드
                    img = Image.open(uploaded_file)
                    
                    # API 요청
                    response = client.models.generate_content(
                        model=model_id,
                        contents=[prompt, img]
                    )
                    
                    # JSON 파싱
                    raw_text = response.text.strip()
                    if raw_text.startswith("```"):
                        raw_text = raw_text.split("\n", 1)[1].rsplit("\n", 1)[0].strip()
                    
                    data = json.loads(raw_text)
                    
                    # 실패 판단
                    missing_count = 0
                    for key in ["date", "store_name", "supply_price"]:
                        if data.get(key, "없음") in ["없음", "알 수 없음"]:
                            missing_count += 1
                    
                    if missing_count >= 2:
                        results.append({
                            "파일명": file_name,
                            "날짜": "실패",
                            "상호명": "실패",
                            "공급가액": 0,
                            "부가세": 0,
                            "합계금액": 0,
                            "부가세포함": "미포함",
                            "카테고리": "실패",
                            "상태": "인식 불가"
                        })
                    else:
                        # 숫자 변환 (콤마 제거 등)
                        def to_int(val):
                            try:
                                return int(str(val).replace(",", "").replace("원", "").strip())
                            except:
                                return 0

                        supply = to_int(data.get("supply_price", "0"))
                        vat = to_int(data.get("vat", "0"))
                        total = supply + vat
                        vat_included = "포함" if vat > 0 else "미포함"

                        results.append({
                            "파일명": file_name,
                            "날짜": data.get("date", "없음"),
                            "상호명": data.get("store_name", "없음"),
                            "공급가액": supply,
                            "부가세": vat,
                            "합계금액": total,
                            "부가세포함": vat_included,
                            "카테고리": data.get("category", "기타"),
                            "상태": "성공"
                        })
                        
                except Exception as e:
                    results.append({
                        "파일명": file_name,
                        "날짜": "실패",
                        "상호명": "실패",
                        "공급가액": 0,
                        "부가세": 0,
                        "합계금액": 0,
                        "부가세포함": "미포함",
                        "카테고리": "실패",
                        "상태": f"에러: {str(e)}"
                    })
                
                progress_bar.progress((i + 1) / len(uploaded_files))

            status_text.text("✅ 모든 파일 처리가 완료되었습니다.")
            
            # 결과 데이터프레임 생성
            df = pd.DataFrame(results)
            
            # 결과 출력
            st.divider()
            st.subheader("📊 분석 결과")
            
            # 실패한 항목(실패, 인식 불가, 에러 등) 빨간색 표시 스타일 지정
            def color_failed(val):
                if val in ["실패", "인식 불가"] or (isinstance(val, str) and val.startswith("에러:")):
                    return "color: #EF4444; font-weight: bold;"
                return ""
            
            st.dataframe(df.style.map(color_failed), use_container_width=True)

            # 요약 정보
            success_count = len(df[df["상태"] == "성공"])
            fail_count = len(results) - success_count
            st.markdown(f"### ✅ 성공 {success_count}건 | ❌ 실패 {fail_count}건")

            # 엑셀 다운로드 버튼
            output = io.BytesIO()
            
            # 합계 행 추가 (엑셀용)
            df_excel = df.copy()
            total_sum_val = pd.to_numeric(df_excel["합계금액"], errors='coerce').sum()
            
            summary_row = pd.Series({col: "" for col in df_excel.columns})
            summary_row["파일명"] = "전체 합계"
            summary_row["합계금액"] = total_sum_val
            df_excel = pd.concat([df_excel, summary_row.to_frame().T], ignore_index=True)

            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df_excel.to_excel(writer, index=False, sheet_name='분석결과')
            
            excel_data = output.getvalue()
            st.download_button(
                label="📥 엑셀 다운로드",
                data=excel_data,
                file_name="receipt_results.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
