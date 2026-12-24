import { CitizenServices } from './contracts';
import { createLiveCitizenServices } from './live/livePortalServices';

/**
 * Authoritative service factory for the Citizen Portal.
 * Connects to the CIPHER Python FastAPI backend (/api/v1/intake/* & /api/v1/citizen/*).
 */
export function createCitizenServices(): CitizenServices {
  return createLiveCitizenServices();
}
