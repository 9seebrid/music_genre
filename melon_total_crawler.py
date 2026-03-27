import os
import time
import pandas as pd
from pathlib import Path
from tkinter import Tk, Label, Entry, Button, Checkbutton, IntVar, filedialog, messagebox, Frame, Radiobutton, StringVar

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

# 통합 장르 맵: 국가가 추가되면 이 딕셔너리에 내용만 추가하면 됩니다.
TOTAL_GENRE_MAP = {
    "KOR": {
        "발라드": {"code": "GN0100", "eng": "ballad"},
        "댄스": {"code": "GN0200", "eng": "dance"},
        "힙합": {"code": "GN0300", "eng": "hiphop"},
        "알앤비": {"code": "GN0400", "eng": "rnb"},
        "인디": {"code": "GN0500", "eng": "indie"},
        "락메탈": {"code": "GN0600", "eng": "rock_metal"},
        "트로트": {"code": "GN0700", "eng": "trot"},
        "포크": {"code": "GN0800", "eng": "folk"}
    },
    "ENG": {
        "팝_전체": {"code": "GN0900", "eng": "pop_all"},
        "팝_록메탈": {"code": "GN1000", "eng": "pop_rock_metal"},
        "팝_일렉": {"code": "GN1100", "eng": "pop_electronica"},
        "팝_힙합": {"code": "GN1200", "eng": "pop_hiphop"},
        "팝_알앤비": {"code": "GN1300", "eng": "pop_rnb_soul"},
        "팝_포크컨트리": {"code": "GN1400", "eng": "pop_folk_country"}
    }
}

class MelonTotalCrawlerUI:
    def __init__(self, master):
        self.master = master
        master.title("멜론 통합 장르 수집기 (v3.0)")
        master.geometry("500x700")
        
        self.selected_path = ""
        self.country_var = StringVar(value="KOR")
        self.genre_vars = {}

        # 1. 국가 선택
        Label(master, text="1. 국가를 선택하세요", font=('Arial', 10, 'bold')).pack(pady=10)
        c_frame = Frame(master)
        c_frame.pack()
        Radiobutton(c_frame, text="국내 (KOR)", variable=self.country_var, value="KOR", command=self.refresh_genres).grid(row=0, column=0, padx=20)
        Radiobutton(c_frame, text="해외 (ENG)", variable=self.country_var, value="ENG", command=self.refresh_genres).grid(row=0, column=1, padx=20)

        # 2. 장르 선택 영역 (국가 선택에 따라 바뀜)
        Label(master, text="\n2. 수집할 장르를 선택하세요", font=('Arial', 10, 'bold')).pack(pady=10)
        self.genre_frame = Frame(master)
        self.genre_frame.pack()
        self.refresh_genres()

        # 3. 페이지 수 설정
        Label(master, text="\n3. 장르당 수집할 페이지 수 (1~50)", font=('Arial', 10, 'bold')).pack()
        self.page_entry = Entry(master, justify='center', width=10)
        self.page_entry.insert(0, "50")
        self.page_entry.pack(pady=5)

        # 4. 저장 경로 설정
        Label(master, text="\n4. 저장 경로를 설정하세요", font=('Arial', 10, 'bold')).pack()
        self.path_label = Label(master, text="선택된 경로 없음", fg="blue", wraplength=400)
        self.path_label.pack(pady=5)
        Button(master, text="저장 폴더 선택", command=self.select_directory).pack()

        # 시작 버튼
        self.start_btn = Button(master, text="🚀 인기순 수집 시작", command=self.start_process, 
                                bg="#00CD3C", fg="white", font=('Arial', 11, 'bold'), width=30, height=2)
        self.start_btn.pack(pady=30)

    def refresh_genres(self):
        """선택된 국가에 따라 장르 체크박스 목록을 갱신합니다."""
        for widget in self.genre_frame.winfo_children():
            widget.destroy()
        
        self.genre_vars = {}
        current_country = self.country_var.get()
        genres = TOTAL_GENRE_MAP[current_country]
        
        for i, name in enumerate(genres.keys()):
            var = IntVar()
            chk = Checkbutton(self.genre_frame, text=name, variable=var)
            chk.grid(row=i//2, column=i%2, sticky="w", padx=20)
            self.genre_vars[name] = var

    def select_directory(self):
        path = filedialog.askdirectory(title="데이터를 저장할 메인 폴더를 선택하세요")
        if path:
            self.selected_path = path
            self.path_label.config(text=f"선택됨: {path}", fg="black")

    def start_process(self):
        if not self.selected_path:
            messagebox.showwarning("경고", "먼저 저장 폴더를 선택해 주세요.")
            return

        selected_genres = [name for name, var in self.genre_vars.items() if var.get() == 1]
        if not selected_genres:
            messagebox.showwarning("경고", "최소 하나 이상의 장르를 선택하세요.")
            return

        try:
            max_pages = int(self.page_entry.get())
        except:
            messagebox.showerror("에러", "페이지 수는 숫자로 입력해주세요.")
            return

        self.run_crawler(selected_genres, max_pages)

    def run_crawler(self, selected_genres, max_pages):
        options = Options()
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
        
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        current_country = self.country_var.get()
        
        try:
            for genre_name in selected_genres:
                genre_info = TOTAL_GENRE_MAP[current_country][genre_name]
                gnr_code = genre_info["code"]
                eng_folder = genre_info["eng"]
                
                # 경로 설정: 국가(kor/eng) 하위 장르 폴더 생성
                genre_base_path = Path(self.selected_path) / "data" / current_country.lower() / "genre" / eng_folder
                csv_path = genre_base_path / "csv"
                mp3_path = genre_base_path / "mp3"
                
                csv_path.mkdir(parents=True, exist_ok=True)
                mp3_path.mkdir(parents=True, exist_ok=True)

                driver.get(f"https://www.melon.com/genre/song_list.htm?gnrCode={gnr_code}")
                time.sleep(2)

                # 인기순 정렬 클릭 로직 적용
                try:
                    popular_sort_btn = WebDriverWait(driver, 10).until(
                        EC.element_to_be_clickable((By.XPATH, "//a[contains(text(), '인기순')]"))
                    )
                    popular_sort_btn.click()
                    time.sleep(1.5)
                    print(f"🔥 {genre_name} 인기순 정렬 완료!")
                except:
                    print(f"⚠️ {genre_name} 인기순 버튼 클릭 실패")

                results = []
                for page in range(max_pages):
                    start_index = (page * 50) + 1
                    print(f"🌍 [{current_country}-{genre_name}] {page+1}/{max_pages} 페이지 수집 중...")
                    driver.execute_script(f"pageObj.sendPage('{start_index}');")
                    
                    try:
                        WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.CSS_SELECTOR, "#frm table tbody tr")))
                        time.sleep(1.5)
                        
                        rows = driver.find_elements(By.CSS_SELECTOR, "#frm table tbody tr")
                        for row in rows:
                            try:
                                title = row.find_element(By.CSS_SELECTOR, "div.rank01 a").text.strip()
                                artist = row.find_element(By.CSS_SELECTOR, "div.rank02 a").text.strip()
                                album = row.find_element(By.CSS_SELECTOR, "div.rank03 a").text.strip()
                                img_url = row.find_element(By.CSS_SELECTOR, "img").get_attribute("src").replace("/resize/120/", "/resize/800/")
                                results.append({"가수": artist, "곡명": title, "앨범": album, "앨범아트": img_url})
                            except: continue
                    except: print(f"⚠️ {page+1}페이지 로딩 실패")

                # 저장 및 중복 제거
                new_df = pd.DataFrame(results)
                file_path = csv_path / f"{eng_folder}.csv"
                if file_path.exists():
                    existing_df = pd.read_csv(file_path)
                    combined_df = pd.concat([existing_df, new_df], ignore_index=True)
                    combined_df.drop_duplicates(subset=['가수', '곡명'], keep='first', inplace=True)
                    combined_df.to_csv(file_path, index=False, encoding="utf-8-sig")
                else:
                    new_df.drop_duplicates(subset=['가수', '곡명'], keep='first', inplace=True)
                    new_df.to_csv(file_path, index=False, encoding="utf-8-sig")

                print(f"✅ {genre_name} 완료!")

            messagebox.showinfo("완료", f"{current_country} 장르 수집이 모두 완료되었습니다!")
        finally:
            driver.quit()

if __name__ == "__main__":
    root = Tk()
    ui = MelonTotalCrawlerUI(root)
    root.mainloop()