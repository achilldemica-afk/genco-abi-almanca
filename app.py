import streamlit as st
import fitz  # PyMuPDF
import numpy as np
from PIL import Image, ImageFilter
import io

DPI = 200


def convert_page_colors(page):
    """Convert a PDF page: red background -> white, white text -> black."""
    mat = fitz.Matrix(DPI / 72, DPI / 72)
    pix = page.get_pixmap(matrix=mat)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    arr = np.array(img, dtype=np.uint8)

    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    # Identify the red region (background)
    red_mask = (r > 140) & (g < 110) & (b < 110)

    # Dilate the red mask to include text pixels within the red area
    mask_img = Image.fromarray(red_mask.astype(np.uint8) * 255, mode="L")
    for _ in range(3):
        mask_img = mask_img.filter(ImageFilter.MaxFilter(7))
    dilated = np.array(mask_img) > 127

    # Within the dilated region, identify white/light pixels (text)
    white_mask = dilated & (r > 190) & (g > 190) & (b > 190)

    # Light-colored text in the red region
    light_in_red = dilated & ~red_mask & ~white_mask & (
        (r.astype(int) + g.astype(int) + b.astype(int)) > 500
    )

    # Yellow/highlighted text
    yellow_mask = dilated & (r > 180) & (g > 150) & (b < 100) & ~red_mask

    # Apply color changes
    arr[red_mask] = [255, 255, 255]
    arr[white_mask] = [0, 0, 0]
    arr[light_in_red] = [0, 0, 0]
    arr[yellow_mask] = [0, 0, 0]

    return Image.fromarray(arr)


def render_page(page):
    """Render a PDF page as-is."""
    mat = fitz.Matrix(DPI / 72, DPI / 72)
    pix = page.get_pixmap(matrix=mat)
    return Image.frombytes("RGB", [pix.width, pix.height], pix.samples)


def process_pdf(pdf_bytes, skip_first=2, skip_last=1):
    """Process a PDF: convert red pages to white background with black text."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_pages = len(doc)
    converted_images = []

    progress_bar = st.progress(0)
    status_text = st.empty()

    for i, page in enumerate(doc):
        status_text.text(f"Sayfa {i + 1} / {total_pages} isleniyor...")
        progress_bar.progress((i + 1) / total_pages)

        if i < skip_first or i >= total_pages - skip_last:
            img = render_page(page)
        else:
            img = convert_page_colors(page)

        converted_images.append(img)

    doc.close()
    progress_bar.empty()
    status_text.empty()

    output_pdf = images_to_pdf(converted_images)
    return output_pdf, converted_images


def images_to_pdf(images):
    """Convert a list of PIL images to a PDF bytes object."""
    output = io.BytesIO()
    doc = fitz.open()

    for img in images:
        img_bytes = io.BytesIO()
        img.save(img_bytes, format="PNG")
        png_data = img_bytes.getvalue()

        page = doc.new_page(width=img.width * 72 / DPI, height=img.height * 72 / DPI)
        page.insert_image(page.rect, stream=png_data)

    doc.save(output)
    doc.close()
    output.seek(0)
    return output.getvalue()


# --- Streamlit UI ---

st.set_page_config(page_title="Genco Abi Almanca", page_icon="🇩🇪", layout="wide")

st.title("🇩🇪 Genco Abi Almanca")
st.markdown("Kirmizi arka planli PDF'leri **beyaz arka plan + siyah yazi** formatina donusturur.")

with st.sidebar:
    st.header("Ayarlar")
    skip_first = st.number_input(
        "Basta atlanacak sayfa sayisi",
        min_value=0, max_value=20, value=2,
        help="Ilk N sayfa donusturulmez (kapak sayfalari icin)"
    )
    skip_last = st.number_input(
        "Sonda atlanacak sayfa sayisi",
        min_value=0, max_value=20, value=1,
        help="Son N sayfa donusturulmez"
    )

uploaded_files = st.file_uploader(
    "PDF dosyalarini yukleyin",
    type=["pdf"],
    accept_multiple_files=True,
)

if uploaded_files:
    for uploaded_file in uploaded_files:
        st.divider()
        st.subheader(f"📁 {uploaded_file.name}")

        pdf_bytes = uploaded_file.read()

        with st.spinner("Donusturuluyor..."):
            output_pdf, images = process_pdf(
                pdf_bytes,
                skip_first=skip_first,
                skip_last=skip_last,
            )

        st.markdown("**Onizleme:**")
        cols = st.columns(min(4, len(images)))
        for idx, img in enumerate(images):
            with cols[idx % len(cols)]:
                st.image(img, caption=f"Sayfa {idx + 1}", use_container_width=True)

        output_name = uploaded_file.name.replace(".pdf", "_donusturulmus.pdf")
        st.download_button(
            label=f"⬇️ {output_name} indir",
            data=output_pdf,
            file_name=output_name,
            mime="application/pdf",
        )

    st.success("Tum dosyalar donusturuldu!")
