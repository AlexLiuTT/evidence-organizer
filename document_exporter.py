import os
import tempfile
from reportlab.lib.pagesizes import A4, landscape as rl_landscape
from reportlab.platypus import SimpleDocTemplate, Image as RLImage, Spacer, Table, TableStyle
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.section import WD_ORIENT
from PIL import Image

def get_grid_dimensions(layout, orientation, is_landscape_page):
    """
    智能网格逻辑：
    - 纵向截图（手机截图）：应该左右排布 (纵向切割)，否则上下排布会被压得很小（变成1/4）。
    - 横向照片（风景照）：应该上下排布 (横向切割)，否则左右排布会被挤得很窄。
    """
    if layout == 1:
        return 1, 0.95, 0.95
    elif layout == 2:
        if is_landscape_page:
            # 照片为主：上下排 (占满宽，占半高)
            return 1, 0.95, 0.45
        else:
            # 截图为主：左右排 (占半宽，占满高)
            return 2, 0.46, 0.95
    elif layout == 3:
        if is_landscape_page:
            return 1, 0.95, 0.30  # 上下3排
        else:
            return 3, 0.31, 0.95  # 左右3排
    elif layout == 4:
        return 2, 0.46, 0.45      # 无论横纵，四图都是 2x2 四宫格
    return 1, 0.95, 0.95

def calculate_image_size(orig_w, orig_h, layout, is_docx, orientation, is_landscape_page):
    cols, w_ratio, h_ratio = get_grid_dimensions(layout, orientation, is_landscape_page)
    
    if is_docx:
        page_w = 6.0  # 使用稍微保守的可用宽度防止撑破表格
        page_h = 8.5
    else:
        page_w = 460
        page_h = 700
        
    if orientation == "landscape":
        page_w, page_h = page_h, page_w
            
    max_w = page_w * w_ratio
    max_h = page_h * h_ratio
    
    if is_docx:
        orig_w = orig_w / 96.0
        orig_h = orig_h / 96.0
        
    ratio = min(max_w / orig_w, max_h / orig_h)
    draw_w = orig_w * ratio
    draw_h = orig_h * ratio
    
    return draw_w, draw_h, cols

def chunk_list(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i + n]

def save_temp_image(img_obj, compress):
    """保存临时图片。如果启用压缩，则转为JPEG并缩小分辨率。"""
    if compress:
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
        img_copy = img_obj.copy()
        if img_copy.mode != 'RGB':
            img_copy = img_copy.convert('RGB')
        max_dim = 1200
        if img_copy.width > max_dim or img_copy.height > max_dim:
            img_copy.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        img_copy.save(temp_file, format="JPEG", quality=75, optimize=True)
    else:
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
        img_obj.save(temp_file, format="PNG")
    
    temp_file.close()
    return temp_file.name

def export_to_pdf(image_data_list, output_path, layout=2, orientation="portrait", compress=False, mixed_policy="top_bottom"):
    page_size = rl_landscape(A4) if orientation == "landscape" else A4
    doc = SimpleDocTemplate(output_path, pagesize=page_size, 
                            leftMargin=40, rightMargin=40, 
                            topMargin=40, bottomMargin=40)
    story = []
    temp_files = []
    
    try:
        all_info = []
        for item in image_data_list:
            path = save_temp_image(item['image_obj'], compress)
            temp_files.append(path)
            all_info.append({'path': path, 'orig_w': item['image_obj'].width, 'orig_h': item['image_obj'].height})
            
        items_per_page = layout
        
        for page_items in chunk_list(all_info, items_per_page):
            landscape_count = sum(1 for info in page_items if info['orig_w'] > info['orig_h'])
            half_len = len(page_items) / 2.0
            
            if landscape_count == half_len:
                is_landscape_page = (mixed_policy == "top_bottom")
            else:
                is_landscape_page = landscape_count > half_len
            
            # 获取统一的列数结构
            _, _, current_cols = calculate_image_size(page_items[0]['orig_w'], page_items[0]['orig_h'], layout, False, orientation, is_landscape_page)
            
            page_rl_images = []
            for info in page_items:
                draw_w, draw_h, _ = calculate_image_size(info['orig_w'], info['orig_h'], layout, False, orientation, is_landscape_page)
                page_rl_images.append(RLImage(info['path'], width=draw_w, height=draw_h))
                
            table_data = []
            for row_items in chunk_list(page_rl_images, current_cols):
                row = list(row_items)
                while len(row) < current_cols:
                    row.append('')
                table_data.append(row)
            
            t = Table(table_data)
            t.setStyle(TableStyle([
                ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('BOTTOMPADDING', (0,0), (-1,-1), 10),
            ]))
            story.append(t)
            story.append(Spacer(1, 20))
                
        doc.build(story)
    finally:
        for tmp in temp_files:
            if os.path.exists(tmp):
                os.remove(tmp)

def export_to_docx(image_data_list, output_path, layout=2, orientation="portrait", compress=False, mixed_policy="top_bottom"):
    doc = Document()
    
    if orientation == "landscape":
        for section in doc.sections:
            new_width, new_height = section.page_height, section.page_width
            section.orientation = WD_ORIENT.LANDSCAPE
            section.page_width = new_width
            section.page_height = new_height
            
    temp_files = []
    try:
        all_info = []
        for item in image_data_list:
            path = save_temp_image(item['image_obj'], compress)
            temp_files.append(path)
            all_info.append({'path': path, 'orig_w': item['image_obj'].width, 'orig_h': item['image_obj'].height})
            
        items_per_page = layout
        
        for page_items in chunk_list(all_info, items_per_page):
            landscape_count = sum(1 for info in page_items if info['orig_w'] > info['orig_h'])
            half_len = len(page_items) / 2.0
            
            if landscape_count == half_len:
                is_landscape_page = (mixed_policy == "top_bottom")
            else:
                is_landscape_page = landscape_count > half_len
            
            # 获取统一的列数结构
            _, _, current_cols = calculate_image_size(page_items[0]['orig_w'], page_items[0]['orig_h'], layout, True, orientation, is_landscape_page)
            
            # 无论何种排版，全部使用 Table 来强制约束宽高，防止跨页
            needed_rows = (len(page_items) + current_cols - 1) // current_cols
            table = doc.add_table(rows=needed_rows, cols=current_cols)
            table.autofit = True
            
            for idx, info in enumerate(page_items):
                draw_w, _, _ = calculate_image_size(info['orig_w'], info['orig_h'], layout, True, orientation, is_landscape_page)
                row_idx = idx // current_cols
                col_idx = idx % current_cols
                cell = table.rows[row_idx].cells[col_idx]
                p = cell.paragraphs[0]
                p.alignment = 1
                # 消除段落自带的间距，防止撑破单元格
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.space_before = Pt(0)
                
                run = p.add_run()
                run.add_picture(info['path'], width=Inches(draw_w))
            
            doc.add_paragraph()
            
        doc.save(output_path)
    finally:
        for tmp in temp_files:
            if os.path.exists(tmp):
                os.remove(tmp)
