#include <KWindowEffects>
#include <QPainterPath>
#include <QRegion>
#include <QRectF>
#include <QWindow>
#include <QString>

#ifdef HAVE_LAYER_SHELL_QT
#include <LayerShellQt/Window>
#endif

static QRegion rounded_rect_region(int x, int y, int w, int h, int radius) {
    if (w <= 0 || h <= 0) {
        return QRegion();
    }
    const int r = qBound(0, radius, qMin(w, h) / 2);
    if (r <= 1) {
        return QRegion(x, y, w, h);
    }
    QPainterPath path;
    path.addRoundedRect(QRectF(x, y, w, h), r, r);
    // Approximate rounded rect cleanly via polygon fill for KWin blur region
    return QRegion(path.toFillPolygon().toPolygon());
}

extern "C" {

// Returns 1 if LayerShellQt support was compiled into libtahoe_glass.so
int tahoe_glass_has_layer_shell() {
#ifdef HAVE_LAYER_SHELL_QT
    return 1;
#else
    return 0;
#endif
}

// Enable/disable real live KWin compositor blur-behind for a single rounded rect.
// Works natively on Wayland (org_kde_kwin_blur_manager) AND X11 (_KDE_NET_WM_BLUR_BEHIND_REGION).
void tahoe_enable_blur(void* qwindow_ptr, int enable, int x, int y, int w, int h, int radius) {
    if (!qwindow_ptr) return;
    auto* win = static_cast<QWindow*>(qwindow_ptr);
    if (!enable) {
        KWindowEffects::enableBlurBehind(win, false);
        return;
    }
    QRegion reg = rounded_rect_region(x, y, w, h, radius);
    KWindowEffects::enableBlurBehind(win, true, reg);
}

// Enable real live KWin compositor blur-behind for multiple rounded rects (e.g. floating CC tiles).
// Each rect is 5 ints: [x, y, w, h, radius].
void tahoe_enable_blur_rects(void* qwindow_ptr, const int* rects_5, int count) {
    if (!qwindow_ptr) return;
    auto* win = static_cast<QWindow*>(qwindow_ptr);
    if (!rects_5 || count <= 0) {
        KWindowEffects::enableBlurBehind(win, false);
        return;
    }
    QRegion combined;
    for (int i = 0; i < count; ++i) {
        const int base = i * 5;
        combined |= rounded_rect_region(
            rects_5[base + 0],
            rects_5[base + 1],
            rects_5[base + 2],
            rects_5[base + 3],
            rects_5[base + 4]
        );
    }
    KWindowEffects::enableBlurBehind(win, !combined.isEmpty(), combined);
}

// Configure LayerShellQt anchoring natively on Wayland (no xrandr, no kwinrulesrc hacks).
// layer: 0=Background, 1=Bottom, 2=Top, 3=Overlay
// anchors bitmask: 1=Top, 2=Bottom, 4=Left, 8=Right
// keyboard_mode: 0=None, 1=Exclusive, 2=OnDemand
int tahoe_set_layer_shell(
    void* qwindow_ptr,
    int layer,
    int anchors,
    int margin_top,
    int margin_right,
    int margin_bottom,
    int margin_left,
    int keyboard_mode,
    int exclusive_zone,
    const char* scope
) {
#ifdef HAVE_LAYER_SHELL_QT
    if (!qwindow_ptr) return 0;
    auto* win = static_cast<QWindow*>(qwindow_ptr);
    LayerShellQt::Window* lsw = LayerShellQt::Window::get(win);
    if (!lsw) return 0;

    LayerShellQt::Window::Layer ls_layer = LayerShellQt::Window::LayerTop;
    switch (layer) {
        case 0: ls_layer = LayerShellQt::Window::LayerBackground; break;
        case 1: ls_layer = LayerShellQt::Window::LayerBottom; break;
        case 2: ls_layer = LayerShellQt::Window::LayerTop; break;
        case 3: ls_layer = LayerShellQt::Window::LayerOverlay; break;
        default: break;
    }
    lsw->setLayer(ls_layer);

    LayerShellQt::Window::Anchors ls_anchors;
    if (anchors & 1) ls_anchors |= LayerShellQt::Window::AnchorTop;
    if (anchors & 2) ls_anchors |= LayerShellQt::Window::AnchorBottom;
    if (anchors & 4) ls_anchors |= LayerShellQt::Window::AnchorLeft;
    if (anchors & 8) ls_anchors |= LayerShellQt::Window::AnchorRight;
    lsw->setAnchors(ls_anchors);

    lsw->setMargins(QMargins(margin_left, margin_top, margin_right, margin_bottom));

    LayerShellQt::Window::KeyboardInteractivity kb = LayerShellQt::Window::KeyboardInteractivityNone;
    switch (keyboard_mode) {
        case 1: kb = LayerShellQt::Window::KeyboardInteractivityExclusive; break;
        case 2: kb = LayerShellQt::Window::KeyboardInteractivityOnDemand; break;
        default: break;
    }
    lsw->setKeyboardInteractivity(kb);
    lsw->setExclusiveZone(exclusive_zone);
    if (scope && scope[0] != '\0') {
        lsw->setScope(QString::fromUtf8(scope));
    }
    return 1;
#else
    (void)qwindow_ptr; (void)layer; (void)anchors;
    (void)margin_top; (void)margin_right; (void)margin_bottom; (void)margin_left;
    (void)keyboard_mode; (void)exclusive_zone; (void)scope;
    return 0;
#endif
}

} // extern "C"
