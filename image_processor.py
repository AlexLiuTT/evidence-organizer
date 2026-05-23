import os
import logging
from PIL import Image, ImageOps
import pytesseract

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def detect_and_fix_orientation(image_path):
    """
    使用 Tesseract OSD 检测文字方向并自动纠正。
    返回纠正后的 PIL.Image 对象和旋转的角度。
    """
    try:
        # 打开图片并处理 EXIF 方向 (手机照片可能有 EXIF)
        img = Image.open(image_path)
        img = ImageOps.exif_transpose(img)
        
        if img.mode != 'RGB':
            img = img.convert('RGB')
            
        try:
            # --psm 0 表示仅进行 OSD (Orientation and Script Detection) 检测
            osd = pytesseract.image_to_osd(img, config='--psm 0')
            
            rotate_angle = 0
            for line in osd.split('\n'):
                if 'Rotate:' in line:
                    rotate_angle = int(line.split(':')[1].strip())
                    break
            
            # Tesseract 的 Rotate 建议值通常是逆时针旋转度数 (为了达到正向)
            # 在 PIL 中，rotate(angle) 是逆时针旋转。所以我们直接传 -angle 或者转换。
            # 实践中，Tesseract 的 Rotate: 90 意味着图片向右倒了，需要逆时针旋转 90 度。
            # 所以直接使用 img.rotate(rotate_angle, expand=True) 即可。
            if rotate_angle != 0:
                logger.info(f"Detected rotation needed for {os.path.basename(image_path)}: {rotate_angle} degrees")
                corrected_img = img.rotate(rotate_angle, expand=True)
                return corrected_img, rotate_angle
            else:
                return img, 0
                
        except pytesseract.TesseractError as e:
            logger.warning(f"Tesseract OSD 检测失败 (可能是图片中没有足够的文字) {os.path.basename(image_path)}: {e}")
            return img, 0
        except Exception as e:
            logger.warning(f"检测方向时发生错误 {os.path.basename(image_path)}: {e}")
            return img, 0
            
    except Exception as e:
        logger.error(f"无法打开图片 {image_path}: {e}")
        return None, 0
