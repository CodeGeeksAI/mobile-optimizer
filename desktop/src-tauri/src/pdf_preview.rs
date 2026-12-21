//! Render only the selected page to pixels. The webview never opens a PDF.
use serde::Serialize;

#[derive(Serialize)]
pub struct Page {
    pages: usize,
    png: String,
}

#[tauri::command]
pub async fn render_pdf_page(content: String, page: usize) -> Result<Page, String> {
    #[cfg(target_os = "macos")]
    return tauri::async_runtime::spawn_blocking(move || {
        objc2::rc::autoreleasepool(|_| render(&content, page)).ok_or_else(|| "unsupported".into())
    })
    .await
    .map_err(|_| "unsupported")?;

    #[cfg(not(target_os = "macos"))]
    {
        let _ = (content, page);
        Err("unsupported".into())
    }
}

#[cfg(target_os = "macos")]
fn render(content: &str, page: usize) -> Option<Page> {
    use base64::{engine::general_purpose::STANDARD, Engine};
    use objc2::AnyThread;
    use objc2_app_kit::{NSBitmapImageFileType, NSBitmapImageRep};
    use objc2_core_foundation::{CFData, CGPoint, CGRect, CGSize};
    use objc2_core_graphics::{
        CGBitmapContextCreate, CGBitmapContextCreateImage, CGColorSpace, CGContext, CGDataProvider,
        CGImageAlphaInfo, CGPDFBox, CGPDFDocument, CGPDFPage,
    };
    use objc2_foundation::NSDictionary;

    if content.len() > (16usize * 1024 * 1024).div_ceil(3) * 4 {
        return None;
    }
    let pdf = STANDARD.decode(content).ok()?;
    if !pdf.starts_with(b"%PDF-") {
        return None;
    }
    let data = CFData::from_bytes(&pdf);
    let provider = CGDataProvider::with_cf_data(Some(&data))?;
    let document = CGPDFDocument::with_provider(Some(&provider))?;
    let pages = CGPDFDocument::number_of_pages(Some(&document));
    if !(1..=pages).contains(&page) || !CGPDFDocument::is_unlocked(Some(&document)) {
        return None;
    }
    let page = CGPDFDocument::page(Some(&document), page)?;
    let bounds = CGPDFPage::box_rect(Some(&page), CGPDFBox::CropBox);
    let (mut width, mut height) = (bounds.size.width, bounds.size.height);
    if !(width.is_finite() && height.is_finite() && width > 0.0 && height > 0.0) {
        return None;
    }
    if CGPDFPage::rotation_angle(Some(&page)) % 180 != 0 {
        std::mem::swap(&mut width, &mut height);
    }
    let largest = width.max(height);
    let pixels = (
        (1400.0 * (width / largest)).ceil().max(1.0) as usize,
        (1400.0 * (height / largest)).ceil().max(1.0) as usize,
    );
    let canvas = CGRect::new(CGPoint::ZERO, CGSize::new(pixels.0 as _, pixels.1 as _));
    let colors = CGColorSpace::new_device_rgb()?;
    // A null pixel buffer lets Core Graphics allocate and own the bounded backing store.
    let bitmap = unsafe {
        CGBitmapContextCreate(
            std::ptr::null_mut(),
            pixels.0,
            pixels.1,
            8,
            0,
            Some(&colors),
            CGImageAlphaInfo::PremultipliedLast.0,
        )
    }?;
    CGContext::set_rgb_fill_color(Some(&bitmap), 1.0, 1.0, 1.0, 1.0);
    CGContext::fill_rect(Some(&bitmap), canvas);
    let transform = CGPDFPage::drawing_transform(Some(&page), CGPDFBox::CropBox, canvas, 0, true);
    CGContext::concat_ctm(Some(&bitmap), transform);
    CGContext::clip_to_rect(Some(&bitmap), bounds);
    CGContext::draw_pdf_page(Some(&bitmap), Some(&page));
    let image = CGBitmapContextCreateImage(Some(&bitmap))?;
    let bitmap = NSBitmapImageRep::initWithCGImage(NSBitmapImageRep::alloc(), &image);
    // Empty properties are appropriate for the generated PNG.
    let png = unsafe {
        bitmap.representationUsingType_properties(NSBitmapImageFileType::PNG, &NSDictionary::new())
    }?;
    Some(Page {
        pages,
        png: STANDARD.encode(png.to_vec()),
    })
}

#[cfg(all(test, target_os = "macos"))]
mod tests {
    use super::*;
    use base64::{engine::general_purpose::STANDARD, Engine};

    #[test]
    fn displays_each_page_of_a_local_pdf_and_refuses_invalid_pdf() {
        let pdf = include_bytes!(
            "../../../plugins/mobile-optimizer/tests/fixtures/preview-two-pages.pdf"
        );
        let content = STANDARD.encode(pdf);
        objc2::rc::autoreleasepool(|_| {
            let first = render(&content, 1).unwrap();
            let second = render(&content, 2).unwrap();
            assert_eq!(first.pages, 2);
            assert_eq!(second.pages, 2);
            assert!(STANDARD
                .decode(&first.png)
                .unwrap()
                .starts_with(b"\x89PNG\r\n\x1a\n"));
            assert_ne!(first.png, second.png);
            assert!(render(&content, 3).is_none());
            assert!(render(&STANDARD.encode(b"%PDF-invalid"), 1).is_none());
        });
    }
}
