"use strict";
document.querySelectorAll("[data-minimizar]").forEach(button => {
  button.addEventListener("click", () => {
    const panel = document.getElementById(button.dataset.minimizar);
    panel.hidden = !panel.hidden;
    button.setAttribute("aria-expanded", String(!panel.hidden));
    button.setAttribute("aria-label", panel.hidden ? "Restaurar contenido" : "Minimizar contenido");
    button.textContent = panel.hidden ? "+" : "−";
  });
});
const seleccionar = row => {
  document.querySelectorAll("[data-registro]").forEach(item => item.classList.toggle("seleccionada", item === row));
  row.querySelector(".selector-fila").checked = true;
  document.querySelectorAll("[data-accion-seleccion]").forEach(link => {
    const url = row.dataset[link.dataset.accionSeleccion];
    link.setAttribute("aria-disabled", String(!url));
    if (url) { link.href = url; link.removeAttribute("tabindex"); }
    else { link.removeAttribute("href"); link.tabIndex = -1; }
  });
  document.getElementById("estado-seleccion").textContent = row.dataset.editar ? "Calificación seleccionada. Puedes modificar o eliminar." : "Información de Bolsa: solo lectura.";
};
document.querySelectorAll("[data-registro]").forEach(row => {
  row.addEventListener("click", () => seleccionar(row));
  row.querySelector(".selector-fila").addEventListener("change", () => seleccionar(row));
});
document.querySelectorAll("[data-accion-seleccion]").forEach(link => link.addEventListener("click", event => {
  if (link.getAttribute("aria-disabled") === "true") event.preventDefault();
}));
const form = document.querySelector("[data-formulario-calificacion]");
if (form) {
  const instrumento = form.querySelector("[name=instrumento]");
  const mercado = form.querySelector("#mercado-evento");
  if (instrumento && mercado) {
    const actualizarMercado = () => { mercado.value = instrumento.selectedOptions[0]?.dataset.mercado || "Según instrumento"; };
    instrumento.addEventListener("change", actualizarMercado);
    actualizarMercado();
  }
  const modo = form.querySelector("[name=modo]");
  const actualizarModo = () => {
    const montos = modo.value === "montos";
    form.classList.toggle("modo-montos", montos);
    form.querySelectorAll("[data-montos]").forEach(panel => panel.hidden = !montos);
    form.querySelectorAll(".factor-base input").forEach(input => input.readOnly = montos);
  };
  if (modo) { actualizarModo(); modo.addEventListener("change", actualizarModo); }
}
