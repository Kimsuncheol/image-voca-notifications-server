from __future__ import annotations

import os
import sys
from pathlib import Path


TEST_ENV = {
    "PUBLIC_COURSE_PATH_CSAT": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/CSAT/mNaFSzquidDTdaOq1cS0",
    "PUBLIC_COURSE_PATH_IELTS": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/IELTS/Rf6i3q5ahL2M4QbCNiYG",
    "PUBLIC_COURSE_PATH_OPIC": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/OPIc/z7Za1PNsIscd4OTxPcVy",
    "PUBLIC_COURSE_PATH_TOEFL": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/TOEFL/fxj4gjOtD92e3KwwqKsx",
    "PUBLIC_COURSE_PATH_TOEIC": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/TOEIC/DpuRd12DI8VvbQwJnIC3",
    "PUBLIC_COURSE_PATH_TOEIC_SPEAKING": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/TOEIC_SPEAKING/7klu3yi6QnxGKzsYMl0s",
    "PUBLIC_COURSE_PATH_COLLOCATION": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/COLLOCATIONS/Tvcd2s3ImemirNcSNE3E",
    "PUBLIC_COURSE_PATH_TOEFL_IELTS": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/TOEFL_IELTS/ExfdaAbw99wkJxewNvuA",
    "PUBLIC_COURSE_PATH_JLPT_N1": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/JLPT/xOVnfByLiMVAv40e29db/N1/xRl65Wx4UdpGJ8ZgHk4L",
    "PUBLIC_COURSE_PATH_JLPT_N2": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/JLPT/xOVnfByLiMVAv40e29db/N2/ik93XYkp9DsdJ4t5T8sG",
    "PUBLIC_COURSE_PATH_JLPT_N3": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/JLPT/xOVnfByLiMVAv40e29db/N3/8SMrbBhBe6QY6i12GI9Y",
    "PUBLIC_COURSE_PATH_JLPT_N4": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/JLPT/xOVnfByLiMVAv40e29db/N4/LTlcb3WaGyMByGCesZDu",
    "PUBLIC_COURSE_PATH_JLPT_N5": "voca/pdw9crwerFb2qGFltJJY/course/BKQz1pqPyizbHzi1RxKK/JLPT/xOVnfByLiMVAv40e29db/N5/doFKMQQhpwGETmpeQY7Z",
    "INTERNAL_DISPATCH_TOKEN": "test-token",
}

for key, value in TEST_ENV.items():
    os.environ.setdefault(key, value)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
