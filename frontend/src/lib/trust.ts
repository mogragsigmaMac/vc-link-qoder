import { computed, shallowRef } from "vue";
import { capabilities } from "../api/session";

const access = shallowRef<Awaited<ReturnType<typeof capabilities>> | null>(null);

export const trustedEntry = computed(() => window.isSecureContext && access.value?.trusted === true);
export const recoveryEnabled = computed(() => trustedEntry.value && access.value?.recovery_enabled === true);

export async function loadCapabilities(): Promise<void> {
  access.value = await capabilities().catch(() => null);
}
