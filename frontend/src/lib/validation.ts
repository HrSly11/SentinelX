import { z } from "zod";

export const passwordPolicySchema = z
  .string()
  .min(10, "La contraseña debe tener al menos 10 caracteres.")
  .regex(/[A-Z]/, "Debe incluir al menos una letra mayúscula.")
  .regex(/[a-z]/, "Debe incluir al menos una letra minúscula.")
  .regex(/\d/, "Debe incluir al menos un dígito numérico.")
  .regex(/[^A-Za-z0-9]/, "Debe incluir al menos un símbolo especial.");
