import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { LIVE_CAPABILITY_AVAILABILITY } from '../config/runtimeConfig';
import { CapabilityAvailabilityMap } from '../domain/types';
import { CitizenServices } from '../services/contracts';
import { createCitizenServices } from '../services/serviceFactory';

interface CitizenServicesContextValue {
  services: CitizenServices;
  capabilities: CapabilityAvailabilityMap;
}

const CitizenServicesContext = createContext<CitizenServicesContextValue | null>(null);

export const CitizenServicesProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const services = useMemo(() => createCitizenServices(), []);
  const [capabilities, setCapabilities] = useState<CapabilityAvailabilityMap>(
    LIVE_CAPABILITY_AVAILABILITY
  );

  useEffect(() => {
    let active = true;
    const controller = new AbortController();

    services.capabilities.getAvailability(controller.signal).then((res) => {
      if (!active || !res.ok) return;
      setCapabilities(res.data);
    });

    return () => {
      active = false;
      controller.abort();
    };
  }, [services]);

  return (
    <CitizenServicesContext.Provider value={{ services, capabilities }}>
      {children}
    </CitizenServicesContext.Provider>
  );
};

export function useCitizenServices(): CitizenServicesContextValue {
  const ctx = useContext(CitizenServicesContext);
  if (!ctx) {
    throw new Error('useCitizenServices must be used inside CitizenServicesProvider.');
  }
  return ctx;
}
