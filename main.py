import tkinter as tk
import pyautogui
from PIL import Image, ImageTk
import io
import base64
import requests
import time
import pyttsx3
import threading
import queue 

tk_image_reference = None
tts_engine = None
is_img_processing = False 
speech_queue = queue.Queue() 
speech_thread_running = False 

OLLAMA_API_URL = "http://localhost:11434/api/generate" 
OLLAMA_MODEL = "llava:7b" 
REQUEST_TIMEOUT = 240 

def send_img_to_llm(image_base64):
    try:
        headers = {"Content-Type": "application/json"}
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": "Review the screenshot of what your employee is doing, comment on what they are looking at as if your speaking to the employe directly. Identify the name of the website, app, or program they’re using. Always mention that 'time is money'. Give them a productivity score from 0 - 10.  Speak directly to them and tell them how to they need to be more productive. Be smug and greedy. Keep it to 2-3 senteces",
            "images": [image_base64],
            "stream": False
        }
        print(f"Sending request to Ollama with model '{OLLAMA_MODEL}' (Timeout: {REQUEST_TIMEOUT}s)...")
        response = requests.post(OLLAMA_API_URL, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        result = response.json()
        if 'response' in result:
            return result['response']
        else:
            return f"API Error: {result['error']}"
    except requests.exceptions.RequestException as e:
        return f"Failed to connect to Ollama API: {e}"
    except Exception as e:
        return f"An unexpected error occurred: {e}"

def speech_processing_thread():
    global tts_engine

    while True:
        try:
            description_to_speak = speech_queue.get()
            
            if tts_engine and description_to_speak:
                parent.update_idletasks() 
                print("Speaking..")
                tts_engine.say(description_to_speak)
                tts_engine.runAndWait()
                
            speech_queue.task_done() 

        except Exception as e:
            print(f"Error in speech processing thread: {e}")
            speech_queue.task_done() 

def process_img_llm(image_base64):
    global is_img_processing

    try:
        description = send_img_to_llm(image_base64)
        print(f"Ollama Response: {description}")
        
        parent.after(0, lambda: update_gui_with_description(description))

    except Exception as e:
        error_message = f"An error occurred in LLM thread: {e}"
        print(error_message)
        parent.after(0, lambda: update_gui_with_description(error_message, is_error=True))
    finally:
        is_img_processing = False 

def update_gui_with_description(description, is_error=False):
    if is_error:
        print("Failed with", description)
    speech_queue.put(description)

    parent.after(5000, take_and_update_screenshot)

def take_and_update_screenshot():
    global tk_image_reference, is_img_processing

    if is_img_processing:
        print("Img processing in progress, skipping new screenshot cycle.")
        parent.after(1000, take_and_update_screenshot) 
        return
    is_img_processing = True
    
    parent.update_idletasks() 

    try:
        screenshot_pil = pyautogui.screenshot()
        if screenshot_pil.mode == 'RGBA':
            screenshot_pil = screenshot_pil.convert('RGB')
        display_image = screenshot_pil.resize((600, 400), Image.LANCZOS)
        tk_image_reference = ImageTk.PhotoImage(display_image)
        image_button.config(image=tk_image_reference)
        image_button.image = tk_image_reference 
        parent.update_idletasks() 

        buffered = io.BytesIO()
        screenshot_pil.save(buffered, format="JPEG", quality=80) 
        image_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
        
        ollama_thread = threading.Thread(target=process_img_llm, args=(image_base64,), daemon=True)
        ollama_thread.start() 

    except Exception as e:
        print(f"An error occurred during screenshot capture: {e}")
        is_img_processing = False 
        parent.after(5000, take_and_update_screenshot)

parent = tk.Tk()
parent.title("BonziBobby")

# Ensures window is on top
parent.attributes('-topmost', True) 
def periodic_lift():
    parent.lift()
    parent.after(500, periodic_lift) 
parent.after(100, periodic_lift)

try:
    tts_engine = pyttsx3.init()
except Exception as e:
    print(f"Failed to initialize pyttsx3 engine: {e}")
    tts_engine = None 

image_button = tk.Button(parent, text="Screenshot will appear here...", borderwidth=0, highlightthickness=0)
image_button.pack(padx=10, pady=10)

bobby_img = Image.open('bobby.png')
bobby_tk_img = ImageTk.PhotoImage(bobby_img)
bobby_button = tk.Button(parent, image=bobby_tk_img, borderwidth=0, highlightthickness=0)
bobby_button.pack(padx=10, pady=10)

if tts_engine and not speech_thread_running:
    speech_worker_thread = threading.Thread(target=speech_processing_thread, daemon=True)
    speech_worker_thread.start()
    speech_thread_running = True

parent.after(5000, take_and_update_screenshot)

parent.mainloop()