"""Run isolated Harbor verifiers, then grade the authenticated sketch on the host."""
import asyncio
import json
from pathlib import Path

from harbor.models.verifier.result import VerifierResult
from harbor.verifier.verifier import Verifier
from judge_drawings import MANIFEST, REVIEW, atomic, digest, grade_images


class CADVerifier(Verifier):
    async def verify(self):
        if self.step_name == 'reconstruct':
            return await super().verify()
        if self.step_name != 'sketch':
            raise ValueError(f'Unexpected milestone: {self.step_name}')
        frozen = self.trial_paths.step_artifacts_dir('reconstruct')/'submitted.step'
        await self.environment.upload_file(source_path=frozen, target_path='/tmp/harbor-graded.step')
        check = await super().verify()
        logs = self.trial_paths.verifier_dir
        if check.rewards['matches_step']:
            page = int(self.task.paths.task_dir.name.removeprefix('p'))
            row = next(r for r in MANIFEST if r['page'] == page)
            grade = await asyncio.to_thread(grade_images, row, logs/'checked-drawing.png',
                                           REVIEW/f'reference/p{page}.jpg', REVIEW/f'book-pages/p{page}.jpg')
            grade['graded_step_sha256'] = digest(frozen)
            atomic(logs/'astra.json', grade)
            score = grade['total']/100
        else:
            score = 0.0
        rewards = {'reward':score, 'matches_step':check.rewards['matches_step']}
        atomic(logs/'reward.json', rewards)
        return VerifierResult(rewards=rewards)
