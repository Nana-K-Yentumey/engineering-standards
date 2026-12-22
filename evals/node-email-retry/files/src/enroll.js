/**
 * Enrolls a student in a session and emails them a confirmation.
 *
 * @param {{ studentId: number, sessionId: number, email: string }} request
 * @param {{ repository: object, notifier: object, logger: object }} dependencies
 *   `logger` has `info`, `warn` and `error`, each taking a message.
 */
export async function enroll(request, { repository, notifier, logger }) {
  const enrollment = await repository.save({
    studentId: request.studentId,
    sessionId: request.sessionId,
  });
  await notifier.sendConfirmation(request.email, enrollment);
  logger.info(`Enrolled student ${request.studentId} in session ${request.sessionId}`);
  return enrollment;
}
