import os
import glob
import json
import shutil
from dotenv import load_dotenv
from google import genai
from PIL import Image
from openpyxl import Workbook

# 1. .env 파일에서 GEMINI_API_KEY를 읽어옴
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("API 키를 찾을 수 없습니다. .env 파일을 확인해주세요.")
    exit(1)

# google-genai 클라이언트 초기화
client = genai.Client(api_key=api_key)

# 2. 폴더 설정 (receipts, error, outputs)
receipts_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "receipts")
error_dir = os.path.join(receipts_dir, "error")
outputs_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "outputs")

for d in [error_dir, outputs_dir]:
    if not os.path.exists(d):
        os.makedirs(d)

# 3. 엑셀 워크북 초기화
wb = Workbook()
ws_result = wb.active
ws_result.title = "결과"
ws_result.append(["파일명", "날짜", "상호명", "총금액", "부가세"])

ws_fail = wb.create_sheet("실패 목록")
ws_fail.append(["실패한 파일명", "실패 이유"])

image_files = sorted(glob.glob(os.path.join(receipts_dir, "*.[jJ][pP][gG]")) + 
                     glob.glob(os.path.join(receipts_dir, "*.[jJ][pP][eE][gG]")) + 
                     glob.glob(os.path.join(receipts_dir, "*.[pP][nN][gG]")))

if not image_files:
    print(f"'{receipts_dir}' 폴더에 이미지 파일이 없습니다.")
    exit(1)

# AI 모델 및 프롬프트 설정
model_id = "gemini-2.5-flash-lite"
prompt = """이 영수증 이미지를 분석하여 다음 정보를 추출해줘:
1. 날짜 (YYYY-MM-DD 형식)
2. 상호명
3. 총금액 (숫자만)
4. 부가세 (숫자만, 없으면 0)

결과는 반드시 아래 JSON 형식으로만 응답해줘. 코드 블록(```json) 없이 순수 JSON 텍스트만 출력해줘:
{
  "date": "날짜",
  "store_name": "상호명",
  "total_amount": "총금액",
  "vat": "부가세"
}

영수증이 아니거나 정보를 찾을 수 없는 경우 해당 항목을 "없음" 또는 "알 수 없음"으로 표시해줘.
"""

success_count = 0
fail_count = 0

print(f"총 {len(image_files)}개의 파일을 처리합니다.\n")

# 4. 각 파일 처리
for file_path in image_files:
    file_name = os.path.basename(file_path)
    print(f"{file_name} 처리 중...", end="", flush=True)
    
    is_failed = False
    fail_reason = ""
    try:
        # 이미지 로드
        img = Image.open(file_path)
        
        # API 요청
        response = client.models.generate_content(
            model=model_id,
            contents=[prompt, img]
        )
        
        # JSON 파싱
        raw_text = response.text.strip()
        if raw_text.startswith("```"):
            raw_text = raw_text.split("\n", 1)[1].rsplit("\n", 1)[0].strip()
        
        result = json.loads(raw_text)
        
        # 실패 판단 기준 적용
        missing_count = 0
        for key in ["date", "store_name", "total_amount"]:
            val = result.get(key, "없음")
            if val in ["없음", "알 수 없음"]:
                missing_count += 1
        
        if missing_count >= 2:
            is_failed = True
            fail_reason = "영수증 정보 부족 (인식 불가)"
        else:
            success_count += 1
            # 엑셀 기록 (결과 시트)
            ws_result.append([
                file_name, 
                result.get("date", "없음"), 
                result.get("store_name", "없음"), 
                result.get("total_amount", "0"), 
                result.get("vat", "0")
            ])
            print(" 완료")
            print(f"  [결과] {result['store_name']} | {result['total_amount']}원")
            
    except Exception as e:
        print(f" 오류 발생: {e}")
        is_failed = True
        fail_reason = str(e)

    # 실패한 경우 처리
    if is_failed:
        fail_count += 1
        print(f" 실패 ({fail_reason})")
        # 엑셀 기록 (실패 목록 시트)
        ws_fail.append([file_name, fail_reason])
        try:
            shutil.move(file_path, os.path.join(error_dir, file_name))
            print(f"  -> '{file_name}' 파일을 error 폴더로 이동했습니다.")
        except Exception as move_error:
            print(f"  -> 파일 이동 중 오류: {move_error}")

# 5. 엑셀 저장
excel_path = os.path.join(outputs_dir, "results.xlsx")
wb.save(excel_path)
print("-" * 30)
print(f"outputs/results.xlsx 저장 완료")
print(f"최종 요약: 성공 {success_count}건 / 실패 {fail_count}건")
print("-" * 30)
