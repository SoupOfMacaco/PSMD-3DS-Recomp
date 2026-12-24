//! paradise, recompiled ahead of time by 3dsrecomp and run by Zakuro. it
//! still reads the game for everything but the code, so it takes the path
//! to a copy of it the way Zakuro does.

use std::ffi::c_void;
use std::ptr::addr_of;

extern "C" {
    static recomp_abi: u32;
    static recomp_generation: u32;
    static recomp_entry_count: u32;
    static recomp_entries: u8;
    static recomp_module_count: u32;
    static recomp_modules: u8;
    static recomp_origins: u8;
}

fn main() {
    // nombre propio de la ventana (el runtime bifurcado lo lee); se puede cambiar desde fuera
    if std::env::var_os("ZAKURO_WINDOW_TITLE").is_none() {
        std::env::set_var("ZAKURO_WINDOW_TITLE", "Mundo Megamisterioso");
    }
    // texto de la pantalla de carga (debajo de los retratos que tools/carga.py saca de tu copia)
    if std::env::var_os("ZAKURO_SPLASH_TEXT").is_none() {
        std::env::set_var(
            "ZAKURO_SPLASH_TEXT",
            "Port no oficial para PC, hecho por fans\n¿Ves un fallo? Cuéntalo en github.com/SoupOfMacaco/PSMD-3DS-Recomp (Issues)",
        );
    }
    // portatiles con dos graficas: la capa "switchable graphics" de AMD le esconde la dedicada a los programas que no
    // conoce y el juego acababa en la integrada (Radeon 740M en vez de la RTX 3050: la mitad de fotogramas y los vertices
    // en la CPU). Sin la capa Vulkan lista las dos y el runtime ya prefiere la dedicada. PSMD_GPU_CAPA=1 la deja puesta
    if std::env::var_os("PSMD_GPU_CAPA").is_none() && std::env::var_os("DISABLE_LAYER_AMD_SWITCHABLE_GRAPHICS_1").is_none() {
        std::env::set_var("DISABLE_LAYER_AMD_SWITCHABLE_GRAPHICS_1", "1");
    }
    // SAFETY: the tables 3dsrecomp wrote beside the code build.rs links in
    let code = unsafe {
        zakuro::Linked::new(
            0x0004000000174400,
            recomp_abi,
            addr_of!(recomp_entries) as *const c_void,
            recomp_entry_count,
            addr_of!(recomp_modules) as *const c_void,
            recomp_module_count,
        )
        // so that functions a mod or an update changed run in the interpreter
        .with_origins(recomp_generation, addr_of!(recomp_origins) as *const c_void)
    };
    zakuro::run(Some(code));
}
