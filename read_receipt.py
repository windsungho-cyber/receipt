import os
from dotenv import load_dotenv
import google.generativeai as genai
from PIL import Image

# 1. .env 파일에서 API 키를 가져옴
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("API 키를 찾을 수 없습니다. .env 파일을 확인해주세요.")
    exit(1)

genai.configure(api_key=api_key)

# 2. receipts 폴더 안의 첫 번째 사진을 가져옴
receipts_dir = os.path.join(os.path.dirname(__file__), "receipts")
try:
    # 폴더 안의 파일 목록을 가져와 첫 번째 이미지 선택
    files = [f for f in os.listdir(receipts_dir) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
    if not files:
        print("receipts 폴더에 이미지 파일이 없습니다.")
        exit(1)
    
    first_image_name = files[0]
    first_image_path = os.path.join(receipts_dir, first_image_name)
    
    # Pillow로 이미지 열기
    img = Image.open(first_image_path)
    print(f"[{first_image_name}] 파일을 분석합니다...\n")

except FileNotFoundError:
    print("receipts 폴더를 찾을 수 없습니다.")
    exit(1)
except Exception as e:
    print(f"이미지를 불러오는 중 오류가 발생했습니다: {e}")
    exit(1)

# 3. AI 모델 (gemini-2.5-flash) 설정 및 프롬프트 준비
model = genai.GenerativeModel('gemini-2.5-flash')
prompt = """이 영수증에서 날짜, 상호명, 총금액, 부가세를 찾아서 정확히 아래와 같은 표 형태로만 출력해줘.
코드 블록(마크다운) 기호나 부가 설명 없이 표 텍스트만 출력해줘.
총금액과 부가세는 '원', '₩', 쉼표(,) 같은 기호를 모두 빼고 오직 숫자만 써줘.
없는 항목은 '없음'이라고 써줘.

형식:
┌──────────┬────────────────┐
│ 항목     │ 내용           │
├──────────┼────────────────┤
│ 날짜     │ (찾은 날짜)    │
│ 상호명   │ (찾은 상호명)  │
│ 총금액   │ (찾은 총금액)  │
│ 부가세   │ (찾은 부가세)  │
└──────────┴────────────────┘
"""

# 4. AI에게 요청하고 결과를 화면에 출력
try:
    print("AI에게 영수증 분석을 요청 중입니다. 잠시만 기다려주세요...\n")
    response = model.generate_content([prompt, img])
    
    print("========== AI 분석 결과 ==========")
    print(response.text)
    print("==================================")
except Exception as e:
    print(f"AI 요청 중 오류가 발생했습니다: {e}")
