import cv2
import mediapipe as mp
import numpy as np
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils

def calculate_angle(a, b, c):
    a, b, c = np.array(a), np.array(b), np.array(c)
    radians = np.arctan2(c[1]-b[1], c[0]-b[0]) - np.arctan2(a[1]-b[1], a[0]-b[0])
    angle = np.abs(radians * 180.0 / np.pi)
    return 360 - angle if angle > 180.0 else angle

def process_video(video_path, output_path, report_path):
    cap = cv2.VideoCapture(video_path)
    width  = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps    = int(cap.get(cv2.CAP_PROP_FPS))
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    angles = []
    frames_processed = 0
    
    with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret: break
            
            frames_processed += 1
            image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = pose.process(image)
            image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
            
            if results.pose_landmarks:
                mp_drawing.draw_landmarks(image, results.pose_landmarks, mp_pose.POSE_CONNECTIONS)
                landmarks = results.pose_landmarks.landmark
                
                try:
                    s = [landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value].x, landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value].y]
                    e = [landmarks[mp_pose.PoseLandmark.LEFT_ELBOW.value].x, landmarks[mp_pose.PoseLandmark.LEFT_ELBOW.value].y]
                    w = [landmarks[mp_pose.PoseLandmark.LEFT_WRIST.value].x, landmarks[mp_pose.PoseLandmark.LEFT_WRIST.value].y]
                    
                    angle = calculate_angle(s, e, w)
                    # Filter out noise/failed detections
                    if 10 < angle < 180:
                        angles.append(angle)
                except: pass
            
            out.write(image)
            
    cap.release()
    out.release()
    
    # Calculate Final Metrics
    avg_angle = int(np.mean(angles)) if angles else 0
    min_angle = int(np.min(angles)) if angles else 0
    
    # Determine Posture Compactness
    # In a drive, an average angle of 150-170 is elite. Below 140 is "collapsed."
    is_compact = avg_angle > 145
    
    feedback = [
        f"Average Elbow Extension: {avg_angle}°",
        f"Total Frames Analyzed: {frames_processed}",
        f"Posture Status: {'COMPACT' if is_compact else 'COLLAPSED'}"
    ]

    # Coaching Corrections
    if avg_angle < 145:
        feedback.append("CORRECTION: Your lead arm is 'winging'. Tuck the elbow closer to the body line.")
    if min_angle < 120:
        feedback.append("CORRECTION: Significant dip detected. High lead elbow is essential for keeping the ball down.")
    if is_compact:
        feedback.append("COACHING: Excellent extension. You are playing close to the body.")

    generate_pdf(report_path, feedback, avg_angle, frames_processed)
        
    return bool(is_compact), feedback

def generate_pdf(path, feedback, avg_angle, frames):
    try:
        c = canvas.Canvas(path, pagesize=letter)
        c.setFont("Helvetica-Bold", 20)
        c.drawString(100, 750, "Cricket AI: Biomechanical Report")
        
        c.setFont("Helvetica", 12)
        c.drawString(100, 720, f"Analysis Scope: {frames} frames")
        c.drawString(100, 700, f"Average Posture Angle: {avg_angle}°")
        
        c.setFont("Helvetica-Bold", 14)
        c.drawString(100, 660, "Coaching Corrections & Insights:")
        
        y = 630
        c.setFont("Helvetica", 11)
        for item in feedback:
            c.drawString(110, y, f"• {item}")
            y -= 25
            
        c.save()
    except Exception as e:
        print(f"PDF Error: {e}")