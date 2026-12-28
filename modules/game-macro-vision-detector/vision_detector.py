"""
Vision Detector Module for 3D Screw Puzzle Solver
Performs color filtering, contour detection, shape analysis,
and target screw candidate scoring.
"""

import cv2
import numpy as np


class VisionDetector:
    # Calibrated HSV color ranges for screw & box recognition
    # (Hue: 0-180, Sat: 0-255, Val: 0-255)
    COLOR_RANGES = {
        'orange': [((6, 130, 110), (22, 255, 255))],
        'yellow': [((23, 130, 110), (38, 255, 255))],
        'cyan': [((82, 110, 140), (105, 255, 255))],
        'blue': [((106, 130, 80), (130, 255, 255))],
        'red': [((0, 130, 110), (5, 255, 255)), ((170, 130, 110), (180, 255, 255))],
        'purple': [((135, 80, 80), (160, 255, 255))],
        'green': [((40, 100, 80), (80, 255, 255))],
    }

    # BGR display colors for visualization overlay
    DISPLAY_COLORS = {
        'orange': (30, 140, 255),
        'yellow': (0, 230, 255),
        'cyan': (255, 220, 0),
        'blue': (255, 80, 30),
        'red': (40, 40, 255),
        'purple': (220, 40, 180),
        'green': (50, 200, 50),
        'unknown': (180, 180, 180),
    }

    def __init__(self):
        pass

    def classify_hue(self, hue):
        """Map median hue value to standardized color name."""
        if 5 <= hue <= 22:
            return 'orange'
        elif 23 <= hue <= 38:
            return 'yellow'
        elif 82 <= hue <= 105:
            return 'cyan'
        elif 106 <= hue <= 130:
            return 'blue'
        elif hue < 5 or hue >= 170:
            return 'red'
        elif 40 <= hue <= 80:
            return 'green'
        elif 135 <= hue <= 165:
            return 'purple'
        return 'unknown'

    def detect_target_boxes(self, img):
        """
        Detect active target boxes at the top of the screen.
        Returns a list of dicts:
        [{'index': 0, 'color': 'orange', 'rect': (x1, y1, x2, y2), 'confidence': float}, ...]
        """
        if img is None:
            return []

        h, w = img.shape[:2]
        boxes = []

        # Typically 4 box positions along the top row
        # y range roughly 0.095 to 0.205
        by1 = int(0.095 * h)
        by2 = int(0.205 * h)

        for i in range(4):
            bx1 = int((0.045 + i * 0.230) * w)
            bx2 = int((0.265 + i * 0.230) * w)
            box_crop = img[by1:by2, bx1:bx2]
            if box_crop.size == 0:
                continue

            ch, cw = box_crop.shape[:2]
            # Center region brightness and white background ratio
            center_area = box_crop[int(ch * 0.25):int(ch * 0.75), int(cw * 0.25):int(cw * 0.75)]
            center_gray = cv2.cvtColor(center_area, cv2.COLOR_BGR2GRAY)
            gray_val = center_gray.mean()
            white_ratio = float(np.mean(center_gray > 230))

            # Border rim mask
            mask_border = np.zeros((ch, cw), dtype=np.uint8)
            mask_border[:int(ch * 0.18), :] = 255
            mask_border[int(ch * 0.82):, :] = 255
            mask_border[:, :int(cw * 0.15)] = 255
            mask_border[:, int(cw * 0.85):] = 255

            border_pixels = box_crop[mask_border == 255]
            if border_pixels.size == 0:
                continue

            hsv_border = cv2.cvtColor(border_pixels.reshape(-1, 1, 3), cv2.COLOR_BGR2HSV)
            # Filter for saturated color pixels on rim
            sat_pixels = hsv_border[hsv_border[:, 0, 1] > 90]

            if len(sat_pixels) > 40:
                median_h = np.median(sat_pixels[:, 0, 0])
                color_name = self.classify_hue(median_h)
                
                # Active box must have white interior background (white_ratio > 0.3)
                # and a recognized saturated color rim
                is_active = (white_ratio > 0.30 and color_name != 'unknown')
                if is_active:
                    boxes.append({
                        'index': i,
                        'color': color_name,
                        'rect': (bx1, by1, bx2, by2),
                        'confidence': round(len(sat_pixels) / len(hsv_border), 2)
                    })

        return boxes

    def detect_buffer_slots(self, img):
        """
        Check the status of temporary holding slots below the boxes.
        Returns {'total': 5, 'free': int, 'occupied': int, 'slots': list}
        """
        if img is None:
            return {'total': 5, 'free': 5, 'occupied': 0, 'slots': []}

        h, w = img.shape[:2]
        # Buffer row region
        ry1, ry2 = int(0.205 * h), int(0.245 * h)
        rx1, rx2 = int(0.200 * w), int(0.800 * w)

        row_crop = img[ry1:ry2, rx1:rx2]
        if row_crop.size == 0:
            return {'total': 5, 'free': 5, 'occupied': 0, 'slots': []}

        # Expect ~4 to 5 slot positions horizontally
        # Empty slots are dark gray circles (low saturation).
        # Occupied slots have a colored screw head (high saturation).
        slot_data = []
        num_slots = 5
        slot_width = (rx2 - rx1) / num_slots

        free_count = 0
        for i in range(num_slots):
            sx1 = int(rx1 + (i + 0.15) * slot_width)
            sx2 = int(rx1 + (i + 0.85) * slot_width)
            slot_crop = img[ry1:ry2, sx1:sx2]
            if slot_crop.size == 0:
                continue

            hsv = cv2.cvtColor(slot_crop, cv2.COLOR_BGR2HSV)
            sat = hsv[:, :, 1].mean()
            # If saturation is high, it's holding a screw
            is_occupied = (sat > 80)
            if not is_occupied:
                free_count += 1
            slot_data.append({
                'index': i,
                'center': (int((sx1 + sx2) / 2), int((ry1 + ry2) / 2)),
                'occupied': is_occupied
            })

        return {
            'total': num_slots,
            'free': free_count,
            'occupied': num_slots - free_count,
            'slots': slot_data
        }

    def detect_screws(self, img, target_colors=None):
        """
        Detect screws on the 3D model.
        target_colors: list of color names to filter by (e.g. ['orange', 'yellow']), or None for all.
        Returns list of screw dicts sorted by candidate tap priority (score descending).
        """
        if img is None:
            return []

        h, w = img.shape[:2]

        # 3D model active area (excludes top boxes and bottom action buttons)
        grape_y1, grape_y2 = int(0.245 * h), int(0.850 * h)
        grape_x1, grape_x2 = int(0.080 * w), int(0.920 * w)

        roi = img[grape_y1:grape_y2, grape_x1:grape_x2]
        if roi.size == 0:
            return []

        roi_hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        colors_to_check = target_colors if target_colors else self.COLOR_RANGES.keys()

        screws = []
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

        for color_name in colors_to_check:
            if color_name not in self.COLOR_RANGES:
                continue

            ranges = self.COLOR_RANGES[color_name]
            mask = np.zeros(roi_hsv.shape[:2], dtype=np.uint8)
            for lower, upper in ranges:
                mask = cv2.bitwise_or(mask, cv2.inRange(roi_hsv, np.array(lower), np.array(upper)))

            # Morphological cleaning
            cleaned = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

            contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for c in contours:
                area = cv2.contourArea(c)
                # Filter size range for screw head in pixels
                if area < 45 or area > 1600:
                    continue

                x, y, bw, bh = cv2.boundingRect(c)
                aspect = float(bw) / max(bh, 1)
                # Screw heads are roughly circular (aspect ratio 0.45 ~ 2.2)
                if aspect < 0.45 or aspect > 2.2:
                    continue

                M = cv2.moments(c)
                if M['m00'] == 0:
                    continue
                cx = int(M['m10'] / M['m00']) + grape_x1
                cy = int(M['m01'] / M['m00']) + grape_y1

                # Circularity: 4 * pi * area / perimeter^2 (1.0 = perfect circle)
                perimeter = cv2.arcLength(c, True)
                circularity = 4 * np.pi * (area / (perimeter * perimeter + 1e-5))

                # Score: Favor large, front-facing circular screws
                # (Screws on edge silhouettes are tilted and smaller)
                score = area * circularity

                screws.append({
                    'x': cx,
                    'y': cy,
                    'radius': int(np.sqrt(area / np.pi)),
                    'color': color_name,
                    'area': area,
                    'circularity': round(circularity, 2),
                    'score': round(score, 1),
                    'rect': (cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2)
                })

        # Sort highest score first (most prominent & clickable frontal screws)
        screws.sort(key=lambda s: s['score'], reverse=True)
        return screws

    def find_best_screw(self, img, target_box_colors):
        """
        Find the single best screw to tap matching one of the target box colors.
        Returns screw dict or None if no matching screw is visible.
        """
        if not target_box_colors:
            return None

        matching_screws = self.detect_screws(img, target_colors=target_box_colors)
        if not matching_screws:
            return None

        # Return the highest scoring frontal screw
        return matching_screws[0]

    def render_overlay(self, img, target_boxes, all_screws, best_screw=None):
        """
        Draw visual debugging overlay onto the frame.
        Shows detected boxes, candidate screws, and the planned tap action.
        """
        if img is None:
            return None

        overlay = img.copy()

        # 1. Draw Target Boxes
        for box in target_boxes:
            x1, y1, x2, y2 = box['rect']
            b_color = self.DISPLAY_COLORS.get(box['color'], (255, 255, 255))
            cv2.rectangle(overlay, (x1, y1), (x2, y2), b_color, 3)
            label = f"TARGET: {box['color'].upper()}"
            cv2.putText(overlay, label, (x1, max(y1 - 6, 15)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, b_color, 2)

        # 2. Draw Screws
        for s in all_screws:
            cx, cy = s['x'], s['y']
            r = max(s['radius'], 10)
            scolor = self.DISPLAY_COLORS.get(s['color'], (200, 200, 200))
            # Circle border
            cv2.circle(overlay, (cx, cy), r + 2, scolor, 2)
            cv2.putText(overlay, s['color'][:3].upper(), (cx - 10, cy - r - 4),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 255), 1)

        # 3. Highlight Best Screw to Tap
        if best_screw:
            bx, by = best_screw['x'], best_screw['y']
            r = max(best_screw['radius'], 14)
            # Glowing double ring & crosshair
            cv2.circle(overlay, (bx, by), r + 6, (0, 255, 0), 3)
            cv2.circle(overlay, (bx, by), r + 12, (0, 255, 255), 2)
            cv2.drawMarker(overlay, (bx, by), (0, 0, 255), cv2.MARKER_CROSS, 24, 2)
            action_text = f">> TAP {best_screw['color'].upper()} ({bx}, {by}) <<"
            cv2.putText(overlay, action_text, (max(bx - 90, 10), max(by - 22, 25)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)

        return overlay
