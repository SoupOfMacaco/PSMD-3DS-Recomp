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

/// esta el equipo funcionando con bateria (sin cargador)
#[cfg(windows)]
fn con_bateria() -> bool {
    #[repr(C)]
    struct Energia {
        corriente: u8,
        bateria: u8,
        porcentaje: u8,
        estado: u8,
        vida: u32,
        vida_llena: u32,
    }
    #[link(name = "kernel32")]
    extern "system" {
        fn GetSystemPowerStatus(energia: *mut Energia) -> i32;
    }
    let mut energia = Energia { corriente: 255, bateria: 0, porcentaje: 0, estado: 0, vida: 0, vida_llena: 0 };
    // SAFETY: la estructura es SYSTEM_POWER_STATUS y la llamada solo la rellena
    unsafe { GetSystemPowerStatus(&mut energia) != 0 && energia.corriente == 0 }
}

#[cfg(not(windows))]
fn con_bateria() -> bool {
    false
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
    // portatil con bateria: el controlador de NVIDIA deja al juego en 30 imagenes por segundo (ahorro de energia). Se
    // dibuja igual con la dedicada, pero las imagenes se muestran a traves de la integrada, que no tiene ese limite:
    // de 30 a unas 55-60 mostradas. Enchufado no cambia nada. PSMD_BATERIA=0 lo deja como antes
    if con_bateria() && std::env::var_os("ZAKURO_SHOW_GPU").is_none() && std::env::var("PSMD_BATERIA").map_or(true, |v| v != "0") {
        std::env::set_var("ZAKURO_SHOW_GPU", "integrated");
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
