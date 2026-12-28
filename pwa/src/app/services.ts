import { db } from '../db/database';
import { MeasurementsRepository } from '../db/measurements-repository';
import { browserPlatform } from '../sync/deliver';

/** App-wide singletons. Screens receive them as explicit deps so tests can swap them. */
export const services = {
  db,
  repository: new MeasurementsRepository(db),
  now: () => new Date(),
  platform: browserPlatform,
};
